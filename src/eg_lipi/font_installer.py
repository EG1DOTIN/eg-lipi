"""Secure user-level and system-level emoji font installation helpers."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Callable

from eg_lipi.font_detector import PACKAGE_MANAGERS, PackageManagerInfo
from eg_lipi.net import download_https_file
from eg_lipi.paths import get_user_fontconfig_file, get_user_fonts_dir

NOTO_EMOJI_URL = (
    "https://raw.githubusercontent.com/googlefonts/noto-emoji/main/fonts/NotoColorEmoji.ttf"
)
ALLOWED_FONT_EXTENSIONS = {".ttf", ".otf", ".ttc"}
MAX_FONT_BYTES = 80 * 1024 * 1024
_ALLOWED_COMMANDS = {name: (cmd[1:], pkg) for name, cmd, pkg in PACKAGE_MANAGERS}

FONTCONFIG_SNIPPET = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <alias>
    <family>emoji</family>
    <prefer>
      <family>Noto Color Emoji</family>
    </prefer>
  </alias>
</fontconfig>
"""


def refresh_font_cache(target_dir: Path | None = None) -> None:
    """Run fc-cache if available (Linux/fontconfig) to register newly installed fonts."""
    fc_cache = shutil.which("fc-cache")
    if not fc_cache:
        return
    cmd = [fc_cache, "-f"]
    if target_dir is not None:
        cmd.append(str(target_dir))
    subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)


def _register_windows_user_font(font_path: Path) -> None:
    """Register a per-user font in the Windows registry and notify running apps."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        import winreg

        key_path = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"
        suffix = font_path.suffix.lower()
        font_kind = (
            "OpenType"
            if suffix == ".otf"
            else ("TrueType Collection" if suffix == ".ttc" else "TrueType")
        )
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, f"{font_path.stem} ({font_kind})", 0, winreg.REG_SZ, str(font_path))

        ctypes.windll.gdi32.AddFontResourceW(str(font_path))
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)
    except OSError:
        pass


def _write_user_fontconfig() -> None:
    if not sys.platform.startswith("linux"):
        return
    fc_file = get_user_fontconfig_file()
    fc_file.parent.mkdir(parents=True, exist_ok=True)
    if not fc_file.exists():
        fc_file.write_text(FONTCONFIG_SNIPPET, encoding="utf-8")


def _safe_font_destination(target_dir: Path, filename: str) -> Path:
    """Sanitize filename and enforce allowed font extension inside target_dir."""
    clean_name = Path(filename).name
    if Path(clean_name).suffix.lower() not in ALLOWED_FONT_EXTENSIONS:
        raise ValueError(f"Unsupported font extension: {clean_name}")
    dest = (target_dir / clean_name).resolve()
    if dest.parent != target_dir.resolve():
        raise ValueError(f"Unsafe font destination path: {clean_name}")
    return dest


def install_user_emoji_font(
    local_file: Path | None = None,
    url: str = NOTO_EMOJI_URL,
    progress_cb: Callable[[str], None] | None = None,
    fonts_dir: Path | None = None,
) -> Path:
    """Install an emoji font into the current user's fonts directory without root."""
    target_dir = (fonts_dir or get_user_fonts_dir()).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    if local_file is not None:
        resolved_src = local_file.resolve()
        if not resolved_src.is_file():
            raise FileNotFoundError(f"Font file not found: {local_file}")
        if resolved_src.stat().st_size > MAX_FONT_BYTES:
            raise ValueError("Selected font file exceeds maximum allowed size.")
        dest = _safe_font_destination(target_dir, resolved_src.name)
        if progress_cb:
            progress_cb(f"Copying {resolved_src.name}...")
        shutil.copy2(resolved_src, dest)
    else:
        dest = target_dir / "NotoColorEmoji.ttf"
        if progress_cb:
            progress_cb("Downloading NotoColorEmoji.ttf over HTTPS...")

        def on_bytes(done: int, total: int) -> None:
            if progress_cb and total > 0:
                pct = min(100, int(done * 100 / total))
                mb = done / (1024 * 1024)
                progress_cb(f"Downloading NotoColorEmoji.ttf... {pct}% ({mb:.1f} MB)")

        download_https_file(
            url,
            dest,
            timeout=60,
            max_bytes=MAX_FONT_BYTES,
            progress_cb=on_bytes,
        )

    _write_user_fontconfig()
    _register_windows_user_font(dest)
    if progress_cb:
        progress_cb("Refreshing font cache...")
    refresh_font_cache(target_dir)
    return dest


def install_system_emoji_font(
    pkg_info: PackageManagerInfo,
    progress_cb: Callable[[str], None] | None = None,
) -> None:
    """Install the whitelisted system emoji font package via pkexec on Linux."""
    allowed = _ALLOWED_COMMANDS.get(pkg_info.name)
    if allowed is None or pkg_info.package_name != allowed[1]:
        raise ValueError(f"Unsupported or untrusted package manager configuration: {pkg_info.name}")

    exe = shutil.which(pkg_info.name)
    pkexec = shutil.which("pkexec")
    if not exe or not pkexec:
        raise RuntimeError("pkexec or package manager executable is not available.")

    cmd = [pkexec, exe, *allowed[0]]
    if progress_cb:
        progress_cb(f"Running elevated installer ({pkg_info.name})...")

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    tail: deque[str] = deque(maxlen=10)
    assert proc.stdout is not None
    for line in proc.stdout:
        stripped = line.strip()
        if stripped:
            tail.append(stripped)
            if progress_cb:
                progress_cb(stripped)

    try:
        rc = proc.wait(timeout=60)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        raise RuntimeError("Package installation timed out while waiting for exit.") from exc
    if rc != 0:
        detail = f"\n{chr(10).join(tail)}" if tail else ""
        raise RuntimeError(f"Package installation exited with status {rc}.{detail}")

    if progress_cb:
        progress_cb("Refreshing system font cache...")
    refresh_font_cache()
