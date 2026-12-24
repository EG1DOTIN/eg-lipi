"""Tests for on-demand language packs and 100% offline neural translation."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from eg_lipi.translator import (  # noqa: E402
    AvailablePackage,
    InstalledPackage,
    OfflineTranslatorManager,
    is_engine_available,
    verification_sample_for_lang,
)
from eg_lipi.translator_models import (  # noqa: E402
    parse_package_index,
    safe_extract_zip,
    split_sentences,
)


def _make_fake_argosmodel_bytes(
    from_code: str,
    from_name: str,
    to_code: str,
    to_name: str,
    target_prefix: str = "",
    include_sp: bool = True,
) -> bytes:
    buf = io.BytesIO()
    meta = {
        "package_version": "1.1",
        "argos_version": "1.1",
        "from_code": from_code,
        "from_name": from_name,
        "to_code": to_code,
        "to_name": to_name,
        "target_prefix": target_prefix,
    }
    prefix = f"translate-{from_code}_{to_code}-1_1"
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(f"{prefix}/metadata.json", json.dumps(meta))
        if include_sp:
            zf.writestr(f"{prefix}/sentencepiece.model", b"SP-MODEL-BYTES")
        zf.writestr(f"{prefix}/model/model.bin", b"CT2-MODEL-BYTES")
        zf.writestr(f"{prefix}/model/config.json", "{}")
    return buf.getvalue()


class _FakeHTTPResponse:
    def __init__(self, payload: bytes) -> None:
        self._stream = io.BytesIO(payload)
        self.headers = {"Content-Length": str(len(payload))}

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class _FakeSentencePiece:
    def encode(self, text: str, out_type=str):
        return text.split()

    def decode_pieces(self, tokens: list[str]) -> str:
        return " ".join(tokens)


class _FakeTranslator:
    def __init__(self, mapping: dict[str, str]) -> None:
        self._mapping = mapping

    def translate_batch(self, tokenized, target_prefix=None, **_kwargs):
        results = []
        for idx, tokens in enumerate(tokenized):
            joined = " ".join(tokens)
            out = self._mapping.get(joined, f"[offline:{joined}]")
            if target_prefix:
                out = target_prefix[idx][0] + out
            results.append(SimpleNamespace(hypotheses=[out.split()]))
        return results


class TestOfflineTranslatorEdgeCases(unittest.TestCase):
    def test_empty_and_same_language_short_circuit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = OfflineTranslatorManager(data_dir=Path(tmp))
            self.assertEqual(mgr.translate("   ", "en", "hi"), "")
            self.assertEqual(mgr.translate("Hello", "en", "en"), "Hello")
            self.assertEqual(mgr.find_translation_route("en", "en"), [])

    def test_parse_package_index_rejects_http_and_deduplicates(self) -> None:
        raw = json.dumps(
            [
                "not-a-dict",
                {"from_code": "en", "to_code": "hi", "links": ["http://insecure.example.com/a.argosmodel"]},
                {"from_code": "../bad", "to_code": "hi", "links": ["https://example.com/a.argosmodel"]},
                {
                    "code": "translate-en_hi",
                    "from_code": "en",
                    "from_name": "English",
                    "to_code": "hi",
                    "to_name": "Hindi",
                    "package_version": "1.0",
                    "links": ["https://example.com/en_hi_1_0.argosmodel"],
                },
                {
                    "code": "translate-en_hi",
                    "from_code": "en",
                    "from_name": "English",
                    "to_code": "hi",
                    "to_name": "Hindi",
                    "package_version": "1.9",
                    "links": ["https://example.com/en_hi_1_9.argosmodel"],
                },
            ]
        )
        pkgs = parse_package_index(raw)
        self.assertEqual(len(pkgs), 1)
        self.assertEqual(pkgs[0].package_version, "1.9")

    def test_split_sentences(self) -> None:
        self.assertEqual(split_sentences(""), [])
        parts = split_sentences("Hello world! How are you?\nनमस्ते। क्या हाल है?")
        self.assertEqual(parts, ["Hello world!", "How are you?", "नमस्ते।", "क्या हाल है?"])

    def test_zip_slip_and_incomplete_package_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            evil_zip = tmp_path / "evil.argosmodel"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../../outside.txt", "bad")
            with self.assertRaises(ValueError):
                safe_extract_zip(evil_zip, tmp_path / "extract1")

            empty_zip = tmp_path / "empty.argosmodel"
            with zipfile.ZipFile(empty_zip, "w") as zf:
                zf.writestr("readme.txt", "no metadata")
            with self.assertRaises(FileNotFoundError):
                safe_extract_zip(empty_zip, tmp_path / "extract2")

            mgr = OfflineTranslatorManager(data_dir=tmp_path / "mgr")
            pkg = AvailablePackage("c", "en", "English", "hi", "Hindi", "1.0", "https://example.com/bad.argosmodel")
            missing_sp = _make_fake_argosmodel_bytes("en", "English", "hi", "Hindi", include_sp=False)
            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(missing_sp)),
            ):
                with self.assertRaises(RuntimeError):
                    mgr.download_and_install(pkg)
            self.assertEqual(mgr.list_installed_packages(), [])

    def test_download_verify_offline_translate_pivot_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = OfflineTranslatorManager(data_dir=Path(tmp))
            en_hi_pkg = AvailablePackage(
                "translate-en_hi", "en", "English", "hi", "Hindi", "1.1", "https://example.com/en_hi.argosmodel"
            )
            es_en_pkg = AvailablePackage(
                "translate-es_en", "es", "Spanish", "en", "English", "1.9", "https://example.com/es_en.argosmodel"
            )
            en_hi_bytes = _make_fake_argosmodel_bytes("en", "English", "hi", "Hindi", target_prefix=">>hi<< ")
            es_en_bytes = _make_fake_argosmodel_bytes("es", "Spanish", "en", "English")

            def fake_urlopen(req, timeout=60):
                return _FakeHTTPResponse(en_hi_bytes if "en_hi" in req.full_url else es_en_bytes)

            def fake_get_runner(pkg: InstalledPackage):
                sp = _FakeSentencePiece()
                if (pkg.from_code, pkg.to_code) == ("en", "hi"):
                    tr = _FakeTranslator({"Hello": "नमस्ते", "Good morning": "सुप्रभात"})
                else:
                    tr = _FakeTranslator({"Hello": "Hello", "Buenos dias": "Good morning"})
                return tr, sp, pkg

            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", side_effect=fake_urlopen),
                mock.patch.object(mgr, "_get_runner", side_effect=fake_get_runner),
            ):
                installed_hi = mgr.download_and_install(en_hi_pkg)
                installed_es = mgr.download_and_install(es_en_pkg)
                self.assertEqual(installed_hi.target_prefix, ">>hi<< ")
                self.assertEqual(len(mgr.list_installed_packages()), 2)

            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("Network used offline!")),
                mock.patch.object(mgr, "_get_runner", side_effect=fake_get_runner),
            ):
                self.assertEqual(mgr.translate("Hello", "en", "hi"), "नमस्ते")
                route = mgr.find_translation_route("es", "hi")
                self.assertIsNotNone(route)
                self.assertEqual([(p.from_code, p.to_code) for p in route], [("es", "en"), ("en", "hi")])
                self.assertEqual(mgr.translate("Buenos dias", "es", "hi"), "सुप्रभात")

                mgr.uninstall_package(installed_es)
                self.assertIsNone(mgr.find_translation_route("es", "hi"))
                with self.assertRaises(LookupError):
                    mgr.translate("Buenos dias", "es", "hi")

    def test_download_fails_if_verification_produces_empty_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = OfflineTranslatorManager(data_dir=Path(tmp))
            pkg = AvailablePackage(
                "translate-en_hi", "en", "English", "hi", "Hindi", "1.1", "https://example.com/en_hi.argosmodel"
            )
            bad_bytes = _make_fake_argosmodel_bytes("en", "English", "hi", "Hindi")
            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(bad_bytes)),
                mock.patch.object(
                    mgr,
                    "_get_runner",
                    return_value=(_FakeTranslator({"Hello": "   "}), _FakeSentencePiece(), None),
                ),
            ):
                with self.assertRaises(RuntimeError):
                    mgr.download_and_install(pkg)
            # Fresh install rollback: failed pack must NOT remain installed.
            self.assertEqual(mgr.list_installed_packages(), [])

    def test_upgrade_rollback_uninstall_guard_and_lru_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mgr = OfflineTranslatorManager(data_dir=tmp_path / "mgr", max_loaded_models=2)
            pkg = AvailablePackage(
                "translate-en_hi", "en", "English", "hi", "Hindi", "1.1", "https://example.com/en_hi.argosmodel"
            )
            pack_bytes = _make_fake_argosmodel_bytes("en", "English", "hi", "Hindi")

            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(pack_bytes)),
                mock.patch.object(
                    mgr,
                    "_get_runner",
                    return_value=(_FakeTranslator({"Hello": "नमस्ते"}), _FakeSentencePiece(), None),
                ),
            ):
                installed = mgr.download_and_install(pkg)
                self.assertEqual(len(mgr.list_installed_packages()), 1)

            # Failed upgrade must restore the previous working package cleanly.
            with (
                mock.patch("eg_lipi.translator.is_engine_available", return_value=True),
                mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(pack_bytes)),
                mock.patch.object(
                    mgr,
                    "_get_runner",
                    return_value=(_FakeTranslator({"Hello": "   "}), _FakeSentencePiece(), None),
                ),
            ):
                with self.assertRaises(RuntimeError):
                    mgr.download_and_install(pkg)

            restored = mgr.list_installed_packages()
            self.assertEqual(len(restored), 1)
            self.assertEqual(restored[0].package_version, installed.package_version)
            self.assertFalse((mgr.packages_dir / ".backup_en_hi").exists())

            # Uninstall must reject paths outside packages_dir.
            outside_dir = tmp_path / "outside"
            outside_dir.mkdir()
            evil_pkg = InstalledPackage("evil", "en", "English", "hi", "Hindi", "1.0", "", outside_dir)
            with self.assertRaises(ValueError):
                mgr.uninstall_package(evil_pkg)
            self.assertTrue(outside_dir.exists())

            # Verify language-aware smoke-test phrases.
            self.assertEqual(verification_sample_for_lang("en"), "Hello")
            self.assertEqual(verification_sample_for_lang("hi"), "नमस्ते")
            self.assertEqual(verification_sample_for_lang("fr-FR"), "Bonjour")
            self.assertEqual(verification_sample_for_lang("xx"), "Hello")

            # Verify LRU eviction cap (max_loaded_models=2) and unload_models().
            fake_ct2 = mock.Mock()
            fake_ct2.Translator.side_effect = lambda *_a, **_kw: object()
            fake_spm = mock.Mock()
            fake_spm.SentencePieceProcessor.side_effect = lambda **_kw: object()
            p1 = InstalledPackage("p1", "en", "English", "hi", "Hindi", "1.0", "", mgr.packages_dir / "a")
            p2 = InstalledPackage("p2", "en", "English", "es", "Spanish", "1.0", "", mgr.packages_dir / "b")
            p3 = InstalledPackage("p3", "en", "English", "fr", "French", "1.0", "", mgr.packages_dir / "c")
            with mock.patch.dict(sys.modules, {"ctranslate2": fake_ct2, "sentencepiece": fake_spm}):
                mgr._get_runner(p1)
                mgr._get_runner(p2)
                mgr._get_runner(p1)  # touch p1 so p2 is LRU
                mgr._get_runner(p3)  # evicts p2
                self.assertEqual(list(mgr._loaded_models.keys()), [p1.package_dir, p3.package_dir])
                mgr.unload_models()
                self.assertEqual(len(mgr._loaded_models), 0)

    @unittest.skipUnless(is_engine_available(), "ctranslate2/sentencepiece not installed")
    def test_real_engine_imports(self) -> None:
        import ctranslate2
        import sentencepiece

        self.assertTrue(hasattr(ctranslate2, "Translator"))
        self.assertTrue(hasattr(sentencepiece, "SentencePieceProcessor"))
