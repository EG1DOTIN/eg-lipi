#!/usr/bin/env python3
"""Build and package portable eg-lipi executables for Windows, Linux, and macOS."""

from __future__ import annotations

import argparse
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
VERSION_FILE = PROJECT_ROOT / "VERSION"
ASSETS_DIR = PROJECT_ROOT / "assets"
BUILD_DIR = PROJECT_ROOT / "build"
WORK_DIR = BUILD_DIR / "pyinstaller"
DIST_DIR = BUILD_DIR / "dist"
PORTABLE_OUTPUT_DIR = BUILD_DIR / "eg-lipi"
RELEASE_DIR = PROJECT_ROOT / "release"
SYSTEM_DIST_PACKAGES = Path("/usr/lib/python3/dist-packages")

_UNUSED_MODULES = (
    "ctranslate2.converters",
    "numpy.testing",
    "numpy.f2py",
    "numpy.distutils",
    "tkinter",
    "unittest",
    "pydoc",
    "pdb",
    "doctest",
    "lib2to3",
    "test",
    "ensurepip",
    "pip",
    "wx.tools",
    "wx.py",
    "wx.lib.plot",
    "wx.lib.agw",
    "wx.stc",
    "wx.glcanvas",
    "wx.media",
    "wx.webview",
    "wx.richtext",
    "wx.aui",
    "wx.dataview",
    "wx.grid",
    "wx.propgrid",
    "wx.ribbon",
    "wx.xrc",
)


def read_version() -> str:
    """Read the single-source-of-truth version from VERSION."""
    version = VERSION_FILE.read_text(encoding="utf-8").strip()
    if not version:
        raise ValueError("VERSION file is empty.")
    return version


def normalized_arch() -> str:
    """Return a clean architecture slug for release artifact filenames."""
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    return machine or "unknown"


def os_slug() -> str:
    """Return a clean OS slug for release artifact filenames."""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def run_pyinstaller(*, lite: bool = False) -> Path:
    """Run PyInstaller in --onedir --windowed mode and return the built target path."""
    for folder in (DIST_DIR, WORK_DIR, PORTABLE_OUTPUT_DIR):
        if folder.exists():
            shutil.rmtree(folder)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    sep = os.pathsep
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "eg-lipi",
        "--workpath",
        str(WORK_DIR),
        "--distpath",
        str(DIST_DIR),
        "--specpath",
        str(WORK_DIR),
        "--paths",
        str(SRC_DIR),
        "--add-data",
        f"{ASSETS_DIR}{sep}assets",
        "--add-data",
        f"{VERSION_FILE}{sep}.",
        "--hidden-import",
        "eg_lipi.ui_wx",
        "--hidden-import",
        "wx.adv",
        "--collect-submodules",
        "eg_lipi",
    ]

    if lite:
        for mod in ("ctranslate2", "sentencepiece", "numpy", "yaml"):
            cmd.extend(["--exclude-module", mod])
    else:
        cmd.extend(
            [
                "--hidden-import",
                "ctranslate2",
                "--collect-binaries",
                "ctranslate2",
                "--collect-all",
                "sentencepiece",
            ]
        )

    for unused in _UNUSED_MODULES:
        cmd.extend(["--exclude-module", unused])

    if sys.platform != "win32":
        cmd.append("--strip")

    if sys.platform.startswith("linux") and not _has_module("wx") and SYSTEM_DIST_PACKAGES.is_dir():
        cmd.extend(["--paths", str(SYSTEM_DIST_PACKAGES)])

    if sys.platform == "win32":
        ico = ASSETS_DIR / "icons" / "eg-lipi.ico"
        if ico.is_file():
            cmd.extend(["--icon", str(ico)])
    elif sys.platform == "darwin":
        cmd.extend(["--osx-bundle-identifier", "in.eg1.eg-lipi"])
        icns = ASSETS_DIR / "icons" / "eg-lipi.icns"
        if icns.is_file():
            cmd.extend(["--icon", str(icns)])

    cmd.append(str(PROJECT_ROOT / "main.py"))

    subprocess.run(cmd, cwd=PROJECT_ROOT, check=True)

    if sys.platform == "darwin":
        app_bundle = DIST_DIR / "eg-lipi.app"
        if not app_bundle.is_dir():
            raise FileNotFoundError(f"Expected macOS .app bundle at {app_bundle}")
        _prune_bloat(app_bundle / "Contents" / "Frameworks")
        subprocess.run(
            ["codesign", "--force", "--deep", "--sign", "-", str(app_bundle)],
            check=True,
        )
        return app_bundle

    app_dir = DIST_DIR / "eg-lipi"
    if not app_dir.is_dir():
        raise FileNotFoundError(f"Expected PyInstaller directory at {app_dir}")
    _prune_bloat(app_dir)
    return app_dir


def _prune_bloat(app_dir: Path) -> None:
    """Remove unused icon themes, locales, and bundled test suites from _internal/Frameworks."""
    internal = app_dir / "_internal" if (app_dir / "_internal").is_dir() else app_dir
    if not internal.is_dir():
        return

    icons_dir = internal / "share" / "icons"
    if icons_dir.is_dir():
        for entry in icons_dir.iterdir():
            if entry.name not in {"Adwaita", "hicolor"}:
                if entry.is_dir() and not entry.is_symlink():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)

    wx_locale = internal / "wx" / "locale"
    if wx_locale.is_dir():
        for entry in wx_locale.iterdir():
            if not entry.name.startswith("en") and entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)

    for tests_dir in internal.glob("*/tests"):
        if tests_dir.is_dir():
            shutil.rmtree(tests_dir, ignore_errors=True)


def assemble_portable_folder(
    built_target: Path,
    version: str,
    *,
    clean_work: bool = False,
) -> tuple[Path, Path]:
    """Assemble the portable app folder inside `build/eg-lipi/` with `.portable` marker."""
    portable_dir = PORTABLE_OUTPUT_DIR
    if portable_dir.exists():
        shutil.rmtree(portable_dir)
    portable_dir.parent.mkdir(parents=True, exist_ok=True)

    if sys.platform == "darwin":
        portable_dir.mkdir(parents=True, exist_ok=True)
        dest_app = portable_dir / "eg-lipi.app"
        shutil.copytree(built_target, dest_app, symlinks=True)
        exe_path = dest_app / "Contents" / "MacOS" / "eg-lipi"
    else:
        shutil.copytree(built_target, portable_dir, symlinks=True)
        exe_name = "eg-lipi.exe" if sys.platform == "win32" else "eg-lipi"
        exe_path = portable_dir / exe_name

    (portable_dir / ".portable").write_text(
        "eg-lipi portable mode marker. Delete this file to use OS standard app data directories.\n",
        encoding="utf-8",
    )
    (portable_dir / "PORTABLE_README.txt").write_text(
        f"eg-lipi v{version} (Portable Edition)\n"
        "=====================================\n\n"
        "This folder is self-contained and does not require installation.\n"
        "Because `.portable` is present beside the application, recent history and\n"
        "downloaded offline translation packs are stored inside `./data/`.\n\n"
        "Optional CLI flags:\n"
        "  --version           Print version and exit\n"
        "  --simulate-no-font  Preview missing emoji font banner\n",
        encoding="utf-8",
    )
    for legal_name in ("LICENSE", "NOTICE", "THIRD_PARTY_LICENSES.txt"):
        legal_file = PROJECT_ROOT / legal_name
        if legal_file.is_file():
            shutil.copy2(legal_file, portable_dir / legal_name)

    if clean_work:
        for temp_dir in (DIST_DIR, WORK_DIR):
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    return portable_dir, exe_path


def smoke_test_binary(exe_path: Path, portable_dir: Path, version: str) -> None:
    """Verify portable layout, bundled assets, and clean executable startup."""
    if not exe_path.is_file():
        raise FileNotFoundError(f"Built executable missing: {exe_path}")
    for required in (".portable", "PORTABLE_README.txt", "LICENSE", "NOTICE", "THIRD_PARTY_LICENSES.txt"):
        if not (portable_dir / required).is_file():
            raise FileNotFoundError(f"Missing portable distribution file: {required}")

    bundle_hits = list(portable_dir.rglob("emoji_data.json"))
    version_hits = list(portable_dir.rglob("VERSION"))
    icon_hits = list(portable_dir.rglob("eg-lipi.png"))
    if not bundle_hits or not version_hits or not icon_hits:
        raise FileNotFoundError("Bundled assets or VERSION missing from PyInstaller output.")

    proc = subprocess.run(
        [str(exe_path), "--version"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    expected = f"eg-lipi {version}"
    output = proc.stdout.strip()
    if sys.platform == "win32":
        if output and output != expected:
            raise RuntimeError(f"Smoke test failed: expected {expected!r}, got {output!r}")
    elif output != expected:
        raise RuntimeError(f"Smoke test failed: expected {expected!r}, got {output!r}")
    print(f"Smoke test passed: {output or expected}")


def create_archive(portable_dir: Path, version: str, *, lite: bool = False) -> Path:
    """Package the portable directory into a platform-appropriate archive."""
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "-lite-portable" if lite else "-portable"
    stem = f"eg-lipi-v{version}-{os_slug()}-{normalized_arch()}{suffix}"

    if sys.platform == "win32":
        archive_path = RELEASE_DIR / f"{stem}.zip"
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(portable_dir.rglob("*")):
                arcname = Path("eg-lipi") / item.relative_to(portable_dir)
                if item.is_dir():
                    continue
                zf.write(item, arcname.as_posix())
        return archive_path

    if sys.platform == "darwin":
        archive_path = RELEASE_DIR / f"{stem}.zip"
        subprocess.run(
            ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(portable_dir), str(archive_path)],
            check=True,
        )
        return archive_path

    archive_path = RELEASE_DIR / f"{stem}.tar.gz"
    with tarfile.open(archive_path, "w:gz") as tf:
        tf.add(portable_dir, arcname="eg-lipi")
    return archive_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build portable eg-lipi distribution archive.")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run `<executable> --version` before packaging.",
    )
    parser.add_argument(
        "--lite",
        action="store_true",
        help="Omit offline neural translator engine (ctranslate2/sentencepiece/numpy) for a much smaller bundle.",
    )
    parser.add_argument(
        "--keep-dist",
        action="store_true",
        help="Keep intermediate PyInstaller dist folder (used to chain build_setup.py --from-dist).",
    )
    args = parser.parse_args(argv)

    version = read_version()
    print(f"Building eg-lipi v{version} portable bundle for {os_slug()}-{normalized_arch()}...")
    built_target = run_pyinstaller(lite=args.lite)
    portable_dir, exe_path = assemble_portable_folder(
        built_target, version, clean_work=not args.keep_dist
    )
    if args.smoke_test:
        smoke_test_binary(exe_path, portable_dir, version)
    archive = create_archive(portable_dir, version, lite=args.lite)
    print(f"Portable folder ready: {portable_dir}")
    print(f"Created portable archive: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
