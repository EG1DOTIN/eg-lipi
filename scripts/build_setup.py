#!/usr/bin/env python3
"""Build native OS setup installers (.exe Setup, .deb, .dmg) for eg-lipi."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_portable import (  # noqa: E402
    ASSETS_DIR,
    BUILD_DIR,
    DIST_DIR,
    PROJECT_ROOT,
    RELEASE_DIR,
    normalized_arch,
    os_slug,
    read_version,
    run_pyinstaller,
)

LEGAL_FILES = ("LICENSE", "NOTICE", "THIRD_PARTY_LICENSES.txt")
INNO_APP_ID = "{{9A8F6B2D-7C1E-4D6A-9E3A-1D0B5C7F2E8A}"
DEFAULT_INNO_PATHS = (
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
)


def _deb_arch() -> str:
    arch = normalized_arch()
    return {"x64": "amd64", "arm64": "arm64"}.get(arch, arch)


def _copy_legal_files(dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    for name in LEGAL_FILES:
        src = PROJECT_ROOT / name
        if src.is_file():
            shutil.copy2(src, dest_dir / name)


def _locate_iscc() -> str:
    found = shutil.which("iscc") or shutil.which("ISCC")
    if found:
        return found
    for candidate in DEFAULT_INNO_PATHS:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError(
        "Inno Setup compiler (ISCC.exe) not found. Install Inno Setup 6 to build Windows setup."
    )


def render_inno_script(
    built_dir: Path,
    stage_dir: Path,
    output_dir: Path,
    base_filename: str,
    version: str,
) -> str:
    """Render an Inno Setup (.iss) script installing per-user or system-wide cleanly."""
    ico_path = ASSETS_DIR / "icons" / "eg-lipi.ico"
    setup_icon_line = f'SetupIconFile={ico_path}\n' if ico_path.is_file() else ""
    return (
        "[Setup]\n"
        f"AppId={INNO_APP_ID}\n"
        "AppName=eg-lipi\n"
        f"AppVersion={version}\n"
        "AppPublisher=eg-lipi Authors\n"
        "AppPublisherURL=https://eg1.in\n"
        "AppSupportURL=https://github.com/EG1DOTIN/eg-lipi\n"
        "DefaultDirName={autopf}\\eg-lipi\n"
        "DefaultGroupName=eg-lipi\n"
        "PrivilegesRequired=lowest\n"
        "PrivilegesRequiredOverridesAllowed=dialog\n"
        f"OutputDir={output_dir}\n"
        f"OutputBaseFilename={base_filename}\n"
        f"{setup_icon_line}"
        "UninstallDisplayIcon={app}\\eg-lipi.exe\n"
        "Compression=lzma2/normal\n"
        "SolidCompression=yes\n"
        "WizardStyle=modern\n"
        "ArchitecturesAllowed=x64compatible\n"
        "ArchitecturesInstallIn64BitMode=x64compatible\n\n"
        "[Tasks]\n"
        'Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked\n\n'
        "[Files]\n"
        f'Source: "{built_dir}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs\n'
        f'Source: "{stage_dir}\\*"; DestDir: "{{app}}"; Flags: ignoreversion\n\n'
        "[Icons]\n"
        'Name: "{group}\\eg-lipi"; Filename: "{app}\\eg-lipi.exe"\n'
        'Name: "{group}\\{cm:UninstallProgram,eg-lipi}"; Filename: "{uninstallexe}"\n'
        'Name: "{autodesktop}\\eg-lipi"; Filename: "{app}\\eg-lipi.exe"; Tasks: desktopicon\n\n'
        "[Run]\n"
        'Filename: "{app}\\eg-lipi.exe"; Description: "{cm:LaunchProgram,eg-lipi}"; Flags: nowait postinstall skipifsilent\n'
    )


def build_windows_setup(built_dir: Path, version: str, *, lite: bool = False) -> Path:
    """Build a Windows Inno Setup installer (.exe) without `.portable` marker."""
    suffix = "-lite-setup" if lite else "-setup"
    base_filename = f"eg-lipi-v{version}-windows-{normalized_arch()}{suffix}"
    work = BUILD_DIR / "win_setup"
    stage_dir = work / "legal"
    if work.exists():
        shutil.rmtree(work)
    _copy_legal_files(stage_dir)
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)

    iss_path = work / "eg-lipi.iss"
    iss_path.write_text(
        render_inno_script(built_dir, stage_dir, RELEASE_DIR, base_filename, version),
        encoding="utf-8",
    )
    iscc = _locate_iscc()
    subprocess.run([iscc, str(iss_path)], check=True)
    out_exe = RELEASE_DIR / f"{base_filename}.exe"
    if not out_exe.is_file():
        raise FileNotFoundError(f"Expected Windows setup executable at {out_exe}")
    return out_exe


def _read_unicode_version() -> str:
    """Read the bundled Unicode emoji version from assets/emoji_data.json."""
    emoji_json = ASSETS_DIR / "emoji_data.json"
    try:
        raw = json.loads(emoji_json.read_text(encoding="utf-8"))
        ver = str(raw.get("version", "")).strip()
        if ver:
            return ver
    except (OSError, json.JSONDecodeError):
        pass
    return "latest"


def _dir_size_kb(root: Path) -> int:
    total = 0
    for item in root.rglob("*"):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return max(1, (total + 1023) // 1024)


def build_linux_deb(built_dir: Path, version: str, *, lite: bool = False) -> Path:
    """Build a Debian/Ubuntu `.deb` setup package installing into `/opt/eg-lipi`."""
    suffix = "-lite-setup" if lite else "-setup"
    deb_name = f"eg-lipi-v{version}-linux-{_deb_arch()}{suffix}.deb"
    pkg_root = BUILD_DIR / "deb_pkg"
    if pkg_root.exists():
        shutil.rmtree(pkg_root)

    opt_dir = pkg_root / "opt" / "eg-lipi"
    shutil.copytree(built_dir, opt_dir, symlinks=True)
    _copy_legal_files(opt_dir)
    exe = opt_dir / "eg-lipi"
    if exe.exists():
        os.chmod(exe, 0o755)

    usr_bin = pkg_root / "usr" / "bin"
    usr_bin.mkdir(parents=True, exist_ok=True)
    (usr_bin / "eg-lipi").symlink_to("/opt/eg-lipi/eg-lipi")

    icon_src = ASSETS_DIR / "icons" / "eg-lipi.png"
    icon_dst = pkg_root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps" / "eg-lipi.png"
    if icon_src.is_file():
        icon_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(icon_src, icon_dst)

    apps_dir = pkg_root / "usr" / "share" / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)
    (apps_dir / "eg-lipi.desktop").write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=eg-lipi\n"
        "Comment=Offline Emoji, Math & Special Characters, Hindi Typing, and Translator\n"
        "Exec=/opt/eg-lipi/eg-lipi\n"
        "Icon=eg-lipi\n"
        "Terminal=false\n"
        "Categories=Utility;Office;\n"
        "StartupNotify=true\n",
        encoding="utf-8",
    )

    doc_dir = pkg_root / "usr" / "share" / "doc" / "eg-lipi"
    _copy_legal_files(doc_dir)

    debian_dir = pkg_root / "DEBIAN"
    debian_dir.mkdir(parents=True, exist_ok=True)
    edition_note = " (Lite edition without offline translator engine)" if lite else ""
    unicode_ver = _read_unicode_version()
    installed_kb = _dir_size_kb(pkg_root)
    (debian_dir / "control").write_text(
        "Package: eg-lipi\n"
        f"Version: {version}\n"
        "Section: utils\n"
        "Priority: optional\n"
        f"Architecture: {_deb_arch()}\n"
        f"Installed-Size: {installed_kb}\n"
        "Maintainer: eg-lipi Authors <eg-lipi@users.noreply.github.com>\n"
        "Homepage: https://eg1.in\n"
        f"Description: Portable Emoji, Math, Offline Hindi Typing & Translator{edition_note}\n"
        f" Cross-platform desktop utility for Unicode {unicode_ver} emojis, math & special\n"
        " symbols, offline phonetic Hindi typing with Akshar board, and offline\n"
        " neural translation via CTranslate2 and SentencePiece.\n",
        encoding="utf-8",
    )

    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    out_deb = RELEASE_DIR / deb_name
    subprocess.run(
        ["dpkg-deb", "--build", "--root-owner-group", str(pkg_root), str(out_deb)],
        check=True,
    )
    return out_deb


def build_macos_dmg(built_app: Path, version: str, *, lite: bool = False) -> Path:
    """Build a macOS `.dmg` drag-and-drop installer image."""
    suffix = "-lite-setup" if lite else "-setup"
    dmg_name = f"eg-lipi-v{version}-macos-{normalized_arch()}{suffix}.dmg"
    stage_dir = BUILD_DIR / "dmg_stage"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(built_app, stage_dir / "eg-lipi.app", symlinks=True)
    (stage_dir / "Applications").symlink_to("/Applications")
    _copy_legal_files(stage_dir)

    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    out_dmg = RELEASE_DIR / dmg_name
    subprocess.run(
        [
            "hdiutil",
            "create",
            "-volname",
            f"eg-lipi v{version}",
            "-srcfolder",
            str(stage_dir),
            "-ov",
            "-format",
            "UDZO",
            str(out_dmg),
        ],
        check=True,
    )
    return out_dmg


def smoke_test_setup(setup_path: Path) -> None:
    """Verify the generated native setup package exists and passes structural checks."""
    if not setup_path.is_file() or setup_path.stat().st_size == 0:
        raise FileNotFoundError(f"Setup installer missing or empty: {setup_path}")
    if setup_path.suffix == ".deb":
        subprocess.run(["dpkg-deb", "--info", str(setup_path)], check=True)
        listing = subprocess.run(
            ["dpkg-deb", "--contents", str(setup_path)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for required in ("/opt/eg-lipi/eg-lipi", "/usr/share/applications/eg-lipi.desktop"):
            if required not in listing:
                raise RuntimeError(f"Missing expected entry in .deb: {required}")
    print(f"Setup smoke test passed: {setup_path.name}")


def _resolve_built_target(from_dist: bool, *, lite: bool) -> Path:
    if from_dist:
        candidate = DIST_DIR / ("eg-lipi.app" if sys.platform == "darwin" else "eg-lipi")
        if candidate.is_dir():
            return candidate
        raise FileNotFoundError(f"--from-dist requested but built output not found at {candidate}")
    return run_pyinstaller(lite=lite)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build native OS setup installer for eg-lipi.")
    parser.add_argument(
        "--lite",
        action="store_true",
        help="Label and build Lite edition setup without offline translator runtime.",
    )
    parser.add_argument(
        "--from-dist",
        action="store_true",
        help="Package existing `build/dist/eg-lipi(.app)` without re-running PyInstaller.",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Verify generated setup package integrity after build.",
    )
    args = parser.parse_args(argv)

    version = read_version()
    built = _resolve_built_target(args.from_dist, lite=args.lite)
    print(f"Building eg-lipi v{version} setup installer for {os_slug()}-{normalized_arch()}...")
    if sys.platform == "win32":
        out = build_windows_setup(built, version, lite=args.lite)
    elif sys.platform == "darwin":
        out = build_macos_dmg(built, version, lite=args.lite)
    else:
        out = build_linux_deb(built, version, lite=args.lite)

    if args.smoke_test:
        smoke_test_setup(out)
    print(f"Created native setup installer: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
