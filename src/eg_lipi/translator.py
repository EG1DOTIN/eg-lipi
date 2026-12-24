"""Offline neural translator manager with secure on-demand downloads."""

from __future__ import annotations

import json
import os
import shutil
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Callable

from eg_lipi.net import download_https_file, fetch_https_text, validate_https_url
from eg_lipi.paths import get_app_data_dir
from eg_lipi.translator_models import (
    MAX_MODEL_ARCHIVE_BYTES,
    AvailablePackage,
    InstalledPackage,
    parse_package_index,
    safe_extract_zip,
    split_sentences,
    validate_lang_code,
)

ARGOS_INDEX_URL = (
    "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
)

# Re-export symbols for clean imports
_validate_lang_code = validate_lang_code
_safe_extract_zip = safe_extract_zip


def get_translator_data_dir() -> Path:
    """Return the portable directory for cached indexes and downloaded language packs."""
    return get_app_data_dir("translator")


def is_engine_available() -> bool:
    """Return True if ctranslate2 and sentencepiece are importable."""
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401

        return True
    except ImportError:
        return False


DEFAULT_MAX_LOADED_MODELS = 2
_VERIFY_SAMPLES: dict[str, str] = {
    "en": "Hello",
    "hi": "नमस्ते",
    "es": "Hola",
    "fr": "Bonjour",
    "de": "Hallo",
    "pt": "Olá",
    "it": "Ciao",
    "ru": "Привет",
    "zh": "你好",
    "ja": "こんにちは",
    "ko": "안녕하세요",
    "ar": "مرحبا",
    "bn": "নমস্কার",
    "ta": "வணக்கம்",
    "te": "నమస్కారం",
    "mr": "नमस्कार",
    "ur": "سلام",
}


def verification_sample_for_lang(lang_code: str) -> str:
    """Return a short, source-language-appropriate phrase for offline smoke testing."""
    base = lang_code.split("-")[0].split("_")[0].lower()
    return _VERIFY_SAMPLES.get(base, "Hello")


class OfflineTranslatorManager:
    """Manages on-demand HTTPS language pack downloads and 100% offline translation."""

    def __init__(
        self,
        data_dir: Path | None = None,
        max_loaded_models: int = DEFAULT_MAX_LOADED_MODELS,
    ) -> None:
        self._explicit_dir = data_dir
        self._max_loaded_models = max(1, int(max_loaded_models))
        self._lock = threading.Lock()
        self._loaded_models: OrderedDict[Path, tuple[object, object, InstalledPackage]] = OrderedDict()
        self._installed_cache: list[InstalledPackage] | None = None

    @property
    def data_dir(self) -> Path:
        return self._explicit_dir or get_translator_data_dir()

    @property
    def packages_dir(self) -> Path:
        return self.data_dir / "packages"

    @property
    def index_cache_path(self) -> Path:
        return self.data_dir / "index_cache.json"

    def load_cached_index(self) -> list[AvailablePackage]:
        """Load previously fetched language index from local disk (offline)."""
        if not self.index_cache_path.is_file():
            return []
        try:
            return parse_package_index(self.index_cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError):
            return []

    def fetch_available_packages(self, url: str = ARGOS_INDEX_URL) -> list[AvailablePackage]:
        """Download the latest language package index over HTTPS and cache it atomically."""
        raw_json = fetch_https_text(url, timeout=20)
        packages = parse_package_index(raw_json)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.index_cache_path.with_name(f".{self.index_cache_path.name}.part")
        try:
            tmp_path.write_text(raw_json, encoding="utf-8")
            tmp_path.replace(self.index_cache_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        return packages

    def invalidate_cache(self) -> None:
        """Clear the cached list of installed packages so the next query rescans disk."""
        with self._lock:
            self._installed_cache = None

    def unload_models(self) -> None:
        """Release all cached CTranslate2 / SentencePiece model instances from memory."""
        with self._lock:
            self._loaded_models.clear()

    def list_installed_packages(self, *, use_cache: bool = True) -> list[InstalledPackage]:
        """List all valid locally installed offline language packs."""
        with self._lock:
            if use_cache and self._installed_cache is not None:
                return list(self._installed_cache)

        if not self.packages_dir.is_dir():
            with self._lock:
                self._installed_cache = []
            return []

        installed: list[InstalledPackage] = []
        for entry in sorted(self.packages_dir.iterdir()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            if not (entry / "metadata.json").is_file():
                continue
            if not (entry / "model").is_dir() or not (entry / "sentencepiece.model").is_file():
                continue
            try:
                installed.append(self._load_package_metadata(entry))
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                continue

        sorted_installed = sorted(installed, key=lambda p: (p.from_name.lower(), p.to_name.lower()))
        with self._lock:
            self._installed_cache = sorted_installed
        return list(sorted_installed)

    def download_and_install(
        self,
        package: AvailablePackage,
        progress_cb: Callable[[str], None] | None = None,
    ) -> InstalledPackage:
        """Download an .argosmodel pack over HTTPS, extract safely, and verify offline."""
        if not is_engine_available():
            raise RuntimeError(
                "Offline translation engine (ctranslate2 + sentencepiece) is not installed."
            )

        from_code = validate_lang_code(package.from_code)
        to_code = validate_lang_code(package.to_code)
        validate_https_url(package.download_url)

        self.packages_dir.mkdir(parents=True, exist_ok=True)
        staging_dir = self.packages_dir / f".staging_{from_code}_{to_code}"
        backup_dir = self.packages_dir / f".backup_{from_code}_{to_code}"
        archive_path = self.packages_dir / f".download_{from_code}_{to_code}.argosmodel"
        target_dir = (self.packages_dir / f"{from_code}_{to_code}").resolve()
        if target_dir.parent != self.packages_dir.resolve():
            raise ValueError("Invalid target directory for language pack.")

        for temp_dir in (staging_dir, backup_dir):
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
        staging_dir.mkdir(parents=True, exist_ok=True)
        swapped_in = False

        try:
            if progress_cb:
                progress_cb(f"Downloading {package.label}...")

            def on_bytes(done: int, total: int) -> None:
                if progress_cb and total > 0:
                    pct = min(100, int(done * 100 / total))
                    mb = done / (1024 * 1024)
                    total_mb = total / (1024 * 1024)
                    progress_cb(f"Downloading {package.label}... {pct}% ({mb:.1f}/{total_mb:.1f} MB)")

            download_https_file(
                package.download_url,
                archive_path,
                timeout=120,
                max_bytes=MAX_MODEL_ARCHIVE_BYTES,
                progress_cb=on_bytes,
            )

            if progress_cb:
                progress_cb(f"Extracting {package.label}...")

            extracted_root = safe_extract_zip(archive_path, staging_dir)
            if not (extracted_root / "model").is_dir() or not (extracted_root / "sentencepiece.model").is_file():
                raise RuntimeError(
                    "This language pack does not contain a standard CTranslate2 + SentencePiece model."
                )

            with self._lock:
                self._loaded_models.pop(target_dir, None)
                self._installed_cache = None
                if target_dir.exists():
                    shutil.move(str(target_dir), str(backup_dir))
                shutil.move(str(extracted_root), str(target_dir))
                swapped_in = True

            if progress_cb:
                progress_cb(f"Verifying offline translation for {package.label}...")

            installed_pkg = self._load_package_metadata(target_dir)
            self.verify_package(installed_pkg)
            if backup_dir.exists():
                shutil.rmtree(backup_dir, ignore_errors=True)
            self.invalidate_cache()
            return installed_pkg
        except Exception:
            if swapped_in:
                with self._lock:
                    self._loaded_models.pop(target_dir, None)
                    self._installed_cache = None
                    if target_dir.exists():
                        shutil.rmtree(target_dir, ignore_errors=True)
                    if backup_dir.exists():
                        shutil.move(str(backup_dir), str(target_dir))
            raise
        finally:
            if archive_path.exists():
                archive_path.unlink(missing_ok=True)
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)

    def uninstall_package(self, package: InstalledPackage) -> None:
        """Delete a downloaded language pack from disk after containment validation."""
        packages_root = self.packages_dir.resolve()
        target_dir = package.package_dir.resolve()
        if target_dir.parent != packages_root or target_dir == packages_root:
            raise ValueError(f"Refusing to remove directory outside packages root: {package.package_dir}")
        with self._lock:
            self._loaded_models.pop(target_dir, None)
            self._loaded_models.pop(package.package_dir, None)
            self._installed_cache = None
        if target_dir.exists():
            shutil.rmtree(target_dir)

    def _load_package_metadata(self, package_dir: Path) -> InstalledPackage:
        meta = json.loads((package_dir / "metadata.json").read_text(encoding="utf-8"))
        from_code = validate_lang_code(str(meta["from_code"]))
        to_code = validate_lang_code(str(meta["to_code"]))
        return InstalledPackage(
            code=str(meta.get("code") or package_dir.name),
            from_code=from_code,
            from_name=str(meta.get("from_name") or from_code),
            to_code=to_code,
            to_name=str(meta.get("to_name") or to_code),
            package_version=str(meta.get("package_version") or "1.0"),
            target_prefix=str(meta.get("target_prefix") or ""),
            package_dir=package_dir,
        )

    def _get_runner(self, pkg: InstalledPackage):
        with self._lock:
            cached = self._loaded_models.get(pkg.package_dir)
            if cached is not None:
                self._loaded_models.move_to_end(pkg.package_dir)
                return cached

            import ctranslate2
            import sentencepiece as spm

            sp = spm.SentencePieceProcessor(model_file=str(pkg.package_dir / "sentencepiece.model"))
            translator = ctranslate2.Translator(
                str(pkg.package_dir / "model"),
                device="cpu",
                inter_threads=1,
                intra_threads=max(1, min(4, os.cpu_count() or 2)),
            )
            entry = (translator, sp, pkg)
            self._loaded_models[pkg.package_dir] = entry
            while len(self._loaded_models) > self._max_loaded_models:
                self._loaded_models.popitem(last=False)
            return entry

    def verify_package(self, pkg: InstalledPackage) -> str:
        """Run an offline smoke translation on a downloaded package to verify integrity."""
        sample_in = verification_sample_for_lang(pkg.from_code)
        sample_out = self._translate_with_package(pkg, sample_in)
        if not isinstance(sample_out, str) or not sample_out.strip():
            raise RuntimeError(
                f"Verification failed: {pkg.label} produced empty output for sample input."
            )
        return sample_out

    def find_translation_route(self, from_code: str, to_code: str) -> list[InstalledPackage] | None:
        """Find a direct or 2-hop pivot route across locally installed packages."""
        if from_code == to_code:
            return []

        installed = self.list_installed_packages()
        by_pair = {(p.from_code, p.to_code): p for p in installed}

        direct = by_pair.get((from_code, to_code))
        if direct is not None:
            return [direct]

        pivots = ["en"] + sorted({p.to_code for p in installed if p.to_code != "en"})
        for mid in pivots:
            first = by_pair.get((from_code, mid))
            second = by_pair.get((mid, to_code))
            if first is not None and second is not None:
                return [first, second]
        return None

    def available_languages_map(self) -> dict[str, str]:
        """Return {code: display_name} for all installed languages."""
        langs: dict[str, str] = {}
        for pkg in self.list_installed_packages():
            langs.setdefault(pkg.from_code, pkg.from_name)
            langs.setdefault(pkg.to_code, pkg.to_name)
        return dict(sorted(langs.items(), key=lambda kv: kv[1].lower()))

    def translate(self, text: str, from_code: str, to_code: str) -> str:
        """Translate text completely offline using installed language packs."""
        if not text.strip():
            return ""
        if from_code == to_code:
            return text
        if not is_engine_available():
            raise RuntimeError(
                "Offline translation engine (ctranslate2 + sentencepiece) is not installed."
            )

        route = self.find_translation_route(from_code, to_code)
        if not route:
            raise LookupError(
                f"No offline language pack installed for {from_code} → {to_code}. "
                "Please download the required language pair first."
            )

        current = text
        for pkg in route:
            current = self._translate_with_package(pkg, current)
        return current

    def _translate_with_package(self, pkg: InstalledPackage, text: str) -> str:
        translator, sp, _ = self._get_runner(pkg)
        paragraphs = text.split("\n")
        translated_paragraphs: list[str] = []

        for para in paragraphs:
            if not para.strip():
                translated_paragraphs.append("")
                continue

            sentences = split_sentences(para)
            tokenized = [sp.encode(s, out_type=str) for s in sentences]
            target_prefix = [[pkg.target_prefix]] * len(tokenized) if pkg.target_prefix else None

            results = translator.translate_batch(
                tokenized,
                target_prefix=target_prefix,
                replace_unknowns=True,
                beam_size=4,
                length_penalty=0.2,
            )

            out_sentences: list[str] = []
            for res in results:
                tokens = res.hypotheses[0]
                decoded = sp.decode_pieces(tokens).replace("\u2581", " ").strip()
                if pkg.target_prefix and decoded.startswith(pkg.target_prefix):
                    decoded = decoded[len(pkg.target_prefix) :].lstrip()
                out_sentences.append(decoded)
            translated_paragraphs.append(" ".join(s for s in out_sentences if s))

        return "\n".join(translated_paragraphs)
