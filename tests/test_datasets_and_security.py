"""Tests for datasets, PickerService, portable mode, and security guards."""

from __future__ import annotations

import io
import os
import shutil
import stat
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_DIR / "src"
sys.path.insert(0, str(PROJECT_DIR))
sys.path.insert(0, str(SRC_DIR))

import main as launcher  # noqa: E402
from eg_lipi import __version__  # noqa: E402
from eg_lipi.emoji_data import (  # noqa: E402
    RecentStore,
    filter_chars,
    format_codepoints,
    load_emoji_dataset,
    load_special_chars_dataset,
)
from eg_lipi.net import (  # noqa: E402
    USER_AGENT,
    _HttpsOnlyRedirectHandler,
    download_https_file,
    fetch_https_text,
    validate_https_url,
)
from eg_lipi.paths import (  # noqa: E402
    enable_portable_mode,
    get_app_data_dir,
    get_bundle_root,
    get_portable_root,
    is_portable_mode,
)
from eg_lipi.picker_service import PickerService  # noqa: E402
from eg_lipi.translator_models import safe_extract_zip, validate_lang_code  # noqa: E402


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


class TestPortabilityAndSecurity(unittest.TestCase):
    def test_portable_mode_and_env_override(self) -> None:
        try:
            enable_portable_mode(True)
            self.assertEqual(get_app_data_dir(), PROJECT_DIR / "data")
            self.assertEqual(get_app_data_dir("translator"), PROJECT_DIR / "data" / "translator")
        finally:
            enable_portable_mode(False)

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"EG_LIPI_DATA_DIR": tmp}):
                self.assertEqual(get_app_data_dir(), Path(tmp))

    def test_portable_marker_and_frozen_bundle_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            marker = tmp_path / ".portable"
            marker.write_text("portable\n", encoding="utf-8")

            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "_MEIPASS", str(tmp_path / "_internal"), create=True),
                mock.patch.object(sys, "executable", str(tmp_path / "eg-lipi.exe")),
            ):
                self.assertEqual(get_bundle_root(), (tmp_path / "_internal").resolve())
                self.assertEqual(get_portable_root(), tmp_path.resolve())
                self.assertTrue(is_portable_mode())
                self.assertEqual(get_app_data_dir(), tmp_path.resolve() / "data")

            mac_app = tmp_path / "eg-lipi.app" / "Contents" / "MacOS" / "eg-lipi"
            mac_app.parent.mkdir(parents=True)
            mac_app.write_text("", encoding="utf-8")
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "executable", str(mac_app)),
            ):
                self.assertEqual(get_portable_root(), tmp_path.resolve())

    def test_single_source_of_truth_versioning(self) -> None:
        version_text = (PROJECT_DIR / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version_text, r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
        self.assertEqual(__version__, version_text)
        self.assertEqual(USER_AGENT, f"eg-lipi/{version_text}")
        readme_text = (PROJECT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"version-{version_text}-", readme_text)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = launcher.main(["--version"])
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), f"eg-lipi {version_text}")

        # Simulate Windows --windowed mode where sys.stdout can be None.
        with mock.patch.object(sys, "stdout", None):
            self.assertEqual(launcher.main(["--version"]), 0)

    def test_portable_packaging_assembly_and_archive(self) -> None:
        sys.path.insert(0, str(PROJECT_DIR / "scripts"))
        import build_portable

        version_text = build_portable.read_version()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_built = tmp_path / "built"
            (fake_built / "_internal" / "assets").mkdir(parents=True)
            (fake_built / "_internal" / "assets" / "emoji_data.json").write_text("{}", encoding="utf-8")
            (fake_built / "_internal" / "assets" / "eg-lipi.png").write_bytes(b"PNG")
            (fake_built / "_internal" / "VERSION").write_text(version_text, encoding="utf-8")
            exe_file = fake_built / "eg-lipi"
            exe_file.write_text("#!/bin/sh\necho eg-lipi " + version_text + "\n", encoding="utf-8")

            with (
                mock.patch.object(build_portable, "PORTABLE_OUTPUT_DIR", tmp_path / "build" / "eg-lipi"),
                mock.patch.object(build_portable, "RELEASE_DIR", tmp_path / "release"),
                mock.patch.object(sys, "platform", "linux"),
            ):
                portable_dir, exe_out = build_portable.assemble_portable_folder(fake_built, version_text)
                self.assertTrue((portable_dir / ".portable").is_file())
                self.assertTrue((portable_dir / "LICENSE").is_file())
                self.assertTrue((portable_dir / "NOTICE").is_file())
                self.assertTrue((portable_dir / "THIRD_PARTY_LICENSES.txt").is_file())
                self.assertTrue(exe_out.is_file())

                with mock.patch("subprocess.run") as mock_run:
                    mock_run.return_value = mock.Mock(stdout=f"eg-lipi {version_text}\n")
                    build_portable.smoke_test_binary(exe_out, portable_dir, version_text)
                    mock_run.assert_called_once()

                archive = build_portable.create_archive(portable_dir, version_text)
                self.assertTrue(archive.is_file())
                self.assertIn(version_text, archive.name)

    def test_native_setup_script_generation_and_deb_layout(self) -> None:
        scripts_dir = str(PROJECT_DIR / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import build_portable
        import build_setup

        version_text = build_portable.read_version()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            built = tmp_path / "built"
            built.mkdir()
            (built / "eg-lipi.exe").write_bytes(b"MZ")
            iss = build_setup.render_inno_script(
                built, tmp_path / "legal", tmp_path / "out", "eg-lipi-test-setup", version_text
            )
            self.assertIn(f"AppVersion={version_text}", iss)
            self.assertIn("https://eg1.in", iss)
            self.assertIn("eg-lipi.exe", iss)

            if sys.platform.startswith("linux") and shutil.which("dpkg-deb"):
                linux_built = tmp_path / "linux_built"
                linux_built.mkdir()
                (linux_built / "eg-lipi").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
                with (
                    mock.patch.object(build_setup, "BUILD_DIR", tmp_path / "build"),
                    mock.patch.object(build_setup, "RELEASE_DIR", tmp_path / "release"),
                ):
                    deb = build_setup.build_linux_deb(linux_built, version_text, lite=True)
                    self.assertTrue(deb.is_file())
                    self.assertTrue(deb.name.endswith("-lite-setup.deb"))
                    build_setup.smoke_test_setup(deb)

    def test_https_only_validation_and_size_caps(self) -> None:
        self.assertEqual(
            validate_https_url("https://example.com/file.bin"),
            "https://example.com/file.bin",
        )
        for bad_url in (
            "http://example.com/file.bin",
            "file:///etc/passwd",
            "ftp://example.com/file.bin",
            "ipfs://Qm123",
            "not-a-url",
        ):
            with self.assertRaises(ValueError):
                validate_https_url(bad_url)

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "too_big.bin"
            with mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(b"x" * 200)):
                with self.assertRaises(ValueError):
                    download_https_file("https://example.com/big.bin", dest, max_bytes=100)
                self.assertFalse(dest.exists())
                self.assertFalse((Path(tmp) / ".too_big.bin.part").exists())

            with mock.patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(b"x" * 200)):
                with self.assertRaises(ValueError):
                    fetch_https_text("https://example.com/big.json", max_bytes=100)

            # Malformed Content-Length header should not crash download.
            bad_cl = _FakeHTTPResponse(b"ok")
            bad_cl.headers = {"Content-Length": "not-a-number"}
            dest_ok = Path(tmp) / "ok.bin"
            with mock.patch("urllib.request.urlopen", return_value=bad_cl):
                download_https_file("https://example.com/ok.bin", dest_ok, max_bytes=100)
                self.assertEqual(dest_ok.read_bytes(), b"ok")

        # Redirect handler must reject downgrade to HTTP or file://.
        handler = _HttpsOnlyRedirectHandler()
        import urllib.request

        req = urllib.request.Request("https://example.com/start")
        for bad_target in ("http://example.com/downgrade", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                handler.redirect_request(req, None, 302, "Found", {}, bad_target)

    def test_zip_absolute_path_and_spoofed_size_bomb_protection(self) -> None:
        from eg_lipi import translator_models

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            abs_zip = tmp_path / "abs.argosmodel"
            with zipfile.ZipFile(abs_zip, "w") as zf:
                zf.writestr("/etc/evil.txt", "nope")
            with self.assertRaises(ValueError):
                safe_extract_zip(abs_zip, tmp_path / "out_abs")

            win_zip = tmp_path / "win.argosmodel"
            with zipfile.ZipFile(win_zip, "w") as zf:
                zf.writestr("C:\\Windows\\evil.txt", "nope")
            with self.assertRaises(ValueError):
                safe_extract_zip(win_zip, tmp_path / "out_win")

            bomb_zip = tmp_path / "bomb.argosmodel"
            with zipfile.ZipFile(bomb_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("payload.bin", b"A" * 5000)
            out_bomb = tmp_path / "out_bomb"
            with mock.patch.object(translator_models, "MAX_EXTRACTED_BYTES", 512):
                with self.assertRaises(ValueError):
                    safe_extract_zip(bomb_zip, out_bomb)
            self.assertFalse((out_bomb / "payload.bin").exists())

    def test_symlink_and_lang_code_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sym_zip = tmp_path / "symlink.argosmodel"
            with zipfile.ZipFile(sym_zip, "w") as zf:
                zi = zipfile.ZipInfo("link")
                zi.create_system = 3
                zi.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(zi, "/etc/passwd")
            with self.assertRaises(ValueError):
                safe_extract_zip(sym_zip, tmp_path / "out_sym")

            with self.assertRaises(ValueError):
                validate_lang_code("../etc")
            with self.assertRaises(ValueError):
                validate_lang_code("en/hi")
            self.assertEqual(validate_lang_code("pt-BR"), "pt-BR")


class TestDatasetsAndPickerService(unittest.TestCase):
    def test_load_emoji_dataset_and_special_chars(self) -> None:
        version, categories, by_char = load_emoji_dataset()
        self.assertEqual(version, "16.0")
        self.assertEqual(len(categories), 9)
        self.assertGreater(len(by_char), 3700)
        self.assertIn("😀", by_char)

        _, spec_cats, spec_by_char = load_special_chars_dataset()
        self.assertEqual(len(spec_cats), 6)
        self.assertGreater(len(spec_by_char), 900)
        self.assertIn("∫", spec_by_char)

    def test_picker_service_modes_categories_and_recent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = RecentStore(path=Path(tmp) / "recent.json", limit=3)
            svc = PickerService(recent_store=store)

            self.assertEqual(len(svc.query_entries("emoji", "All")), 1906)
            self.assertEqual(len(svc.query_entries("emoji", "All", include_skin_tones=True)), 3781)
            self.assertEqual(len(svc.query_entries("emoji", "Animals & Nature")), 159)
            self.assertTrue(any(e.char == "∫" for e in svc.query_entries("symbol", "All", query="integral")))

            store.add("😀", mode="emoji")
            store.add("∫", mode="symbol")
            self.assertEqual([e.char for e in svc.query_entries("emoji", "Recent")], ["😀"])
            self.assertEqual([e.char for e in svc.query_entries("symbol", "Recent")], ["∫"])

            # Filling emoji bucket must never evict symbol recents.
            for ch in ("😄", "😁", "😆", "😅"):
                store.add(ch, mode="emoji")
            self.assertEqual([e.char for e in svc.query_entries("symbol", "Recent")], ["∫"])
            reloaded = RecentStore(path=Path(tmp) / "recent.json", limit=3)
            self.assertEqual(reloaded.items(mode="symbol"), ["∫"])
            self.assertEqual(len(reloaded.items(mode="emoji")), 3)

    def test_filter_chars_and_recent_corrupt_json(self) -> None:
        _, categories, _ = load_emoji_dataset()
        all_entries = [e for c in categories for e in c.entries]
        self.assertTrue(any(e.char == "🚀" for e in filter_chars(all_entries, query="  rocket  ")))
        self.assertTrue(any(e.char == "😀" for e in filter_chars(all_entries, query="1f600")))
        self.assertEqual(filter_chars(all_entries, query="zzzznotfoundzzzz"), [])
        self.assertEqual(format_codepoints("😀"), "U+1F600")
        self.assertEqual(format_codepoints(""), "")

        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "recent.json"
            store_path.write_text("{broken json", encoding="utf-8")
            store = RecentStore(path=store_path, limit=3)
            self.assertEqual(store.items(), [])
            store.add("")
            store.add("😀")
            store.add("∫")
            store.add("😀")
            store.add("❤️")
            store.add("→")
            self.assertEqual(store.items(), ["→", "❤️", "😀"])
