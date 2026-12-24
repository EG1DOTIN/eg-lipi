"""Cross-platform emoji font detection and Linux package manager discovery."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from eg_lipi.paths import get_user_fonts_dir

EMOJI_FONT_KEYWORDS = (
    "noto color emoji",
    "notocoloremoji",
    "noto emoji",
    "twemoji",
    "twitter color emoji",
    "emojione",
    "joypixels",
    "openmoji",
    "blobmoji",
    "apple color emoji",
    "segoe ui emoji",
    "seguiemj",
    "symbola",
    "emoji",
)

PACKAGE_MANAGERS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("apt", ("apt", "install", "-y", "fonts-noto-color-emoji"), "fonts-noto-color-emoji"),
    ("dnf", ("dnf", "install", "-y", "google-noto-emoji-color-fonts"), "google-noto-emoji-color-fonts"),
    ("pacman", ("pacman", "-S", "--noconfirm", "noto-fonts-emoji"), "noto-fonts-emoji"),
    ("zypper", ("zypper", "--non-interactive", "install", "noto-coloremoji-fonts"), "noto-coloremoji-fonts"),
    ("apk", ("apk", "add", "font-noto-emoji"), "font-noto-emoji"),
)


@dataclass(frozen=True, slots=True)
class InstalledFont:
    """Represents a detected emoji font installed on the system."""

    family: str
    file_path: str


@dataclass(frozen=True, slots=True)
class FontStatus:
    """Summary of emoji font availability on the system."""

    installed: bool
    fonts: tuple[InstalledFont, ...]
    active_family: str | None
    active_file: str | None


@dataclass(frozen=True, slots=True)
class PackageManagerInfo:
    """Detected Linux package manager and command to install Noto Color Emoji."""

    name: str
    command: tuple[str, ...]
    package_name: str
    has_pkexec: bool


def is_emoji_font_match(family: str, file_path: str) -> bool:
    """Return True if the font family or file path looks like an emoji font."""
    combined = f"{family} {Path(file_path).name}".lower()
    return any(keyword in combined for keyword in EMOJI_FONT_KEYWORDS)


def parse_fc_list_output(output: str) -> list[InstalledFont]:
    """Parse `fc-list --format=%{family}|%{file}\\n` output into unique emoji fonts."""
    seen: set[tuple[str, str]] = set()
    fonts: list[InstalledFont] = []

    for line in output.splitlines():
        if "|" not in line:
            continue
        raw_family, raw_file = line.split("|", 1)
        family = raw_family.split(",")[0].strip()
        file_path = raw_file.strip()
        if not family or not file_path:
            continue
        if is_emoji_font_match(family, file_path):
            key = (family, file_path)
            if key not in seen:
                seen.add(key)
                fonts.append(InstalledFont(family=family, file_path=file_path))

    fonts.sort(key=lambda item: (0 if "color" in item.family.lower() else 1, item.family.lower()))
    return fonts


def _scan_font_directories(dirs: list[Path]) -> list[InstalledFont]:
    """Fallback directory scan for platforms without fontconfig (macOS/Windows)."""
    found: list[InstalledFont] = []
    seen: set[str] = set()
    for folder in dirs:
        if not folder.is_dir():
            continue
        for ext in ("*.ttf", "*.ttc", "*.otf"):
            for path in folder.glob(ext):
                if is_emoji_font_match(path.stem, str(path)) and str(path) not in seen:
                    seen.add(str(path))
                    found.append(InstalledFont(family=path.stem, file_path=str(path)))
    return found


def detect_emoji_fonts(simulate_missing: bool = False) -> FontStatus:
    """Inspect the system to determine whether an emoji font is installed."""
    if simulate_missing:
        return FontStatus(installed=False, fonts=(), active_family=None, active_file=None)

    if shutil.which("fc-list"):
        try:
            proc = subprocess.run(
                ["fc-list", "--format=%{family}|%{file}\n"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                check=False,
            )
            fonts = parse_fc_list_output(proc.stdout)
        except (OSError, subprocess.SubprocessError):
            fonts = []

        active_family: str | None = None
        active_file: str | None = None
        if fonts and shutil.which("fc-match"):
            try:
                match_proc = subprocess.run(
                    ["fc-match", "--format=%{family}|%{file}", "emoji"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=5,
                    check=False,
                )
                if "|" in match_proc.stdout:
                    fam, fpath = match_proc.stdout.split("|", 1)
                    active_family = fam.split(",")[0].strip() or None
                    active_file = fpath.strip() or None
            except (OSError, subprocess.SubprocessError):
                pass

        if not active_family and fonts:
            active_family = fonts[0].family
            active_file = fonts[0].file_path

        return FontStatus(
            installed=bool(fonts),
            fonts=tuple(fonts),
            active_family=active_family,
            active_file=active_file,
        )

    search_dirs: list[Path] = [get_user_fonts_dir()]
    if sys.platform == "darwin":
        search_dirs.extend([Path("/System/Library/Fonts"), Path("/Library/Fonts")])
    elif sys.platform == "win32":
        windir = Path(os.environ.get("WINDIR") or "C:\\Windows")
        search_dirs.append(windir / "Fonts")

    fonts = _scan_font_directories(search_dirs)
    return FontStatus(
        installed=bool(fonts),
        fonts=tuple(fonts),
        active_family=fonts[0].family if fonts else None,
        active_file=fonts[0].file_path if fonts else None,
    )


def detect_package_manager() -> PackageManagerInfo | None:
    """Return the first supported Linux package manager found in PATH."""
    if not sys.platform.startswith("linux"):
        return None
    has_pkexec = shutil.which("pkexec") is not None
    for name, cmd, pkg in PACKAGE_MANAGERS:
        exe = shutil.which(name)
        if exe:
            return PackageManagerInfo(
                name=name,
                command=(exe, *cmd[1:]),
                package_name=pkg,
                has_pkexec=has_pkexec,
            )
    return None
