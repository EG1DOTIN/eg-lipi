#!/usr/bin/env python3
"""Render SVG icon variants into PNG previews and export active PNG/ICO/ICNS app icons."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = PROJECT_ROOT / "assets" / "icons"
VARIANTS_DIR = ICONS_DIR / "variants"
DEFAULT_VARIANT = "02-lipi-dual"


def render_svg_to_png(svg_path: Path, png_path: Path, size: int = 512) -> None:
    """Render an SVG file to a crisp RGBA PNG using rsvg-convert or ImageMagick."""
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run(
            [rsvg, "-w", str(size), "-h", str(size), str(svg_path), "-o", str(png_path)],
            check=True,
        )
        return
    convert = shutil.which("convert")
    if convert:
        subprocess.run(
            [convert, "-background", "none", "-resize", f"{size}x{size}", str(svg_path), str(png_path)],
            check=True,
        )
        return
    raise RuntimeError("Neither rsvg-convert nor ImageMagick convert is available.")


def export_active_icons(variant_name: str = DEFAULT_VARIANT) -> None:
    """Render all SVG variants to PNG and export active eg-lipi.{png,ico,icns}."""
    VARIANTS_DIR.mkdir(parents=True, exist_ok=True)
    for svg_file in sorted(VARIANTS_DIR.glob("*.svg")):
        preview_png = VARIANTS_DIR / f"{svg_file.stem}.png"
        render_svg_to_png(svg_file, preview_png, size=256)

    master_svg = VARIANTS_DIR / f"{variant_name}.svg"
    if not master_svg.is_file():
        raise FileNotFoundError(f"Selected variant SVG not found: {master_svg}")

    master_png = ICONS_DIR / "eg-lipi-512.png"
    render_svg_to_png(master_svg, master_png, size=512)

    img = Image.open(master_png).convert("RGBA")
    img.resize((256, 256), Image.Resampling.LANCZOS).save(ICONS_DIR / "eg-lipi.png", format="PNG")
    img.save(
        ICONS_DIR / "eg-lipi.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    img.save(ICONS_DIR / "eg-lipi.icns", format="ICNS")
    master_png.unlink(missing_ok=True)
    print(f"Exported active app icons from {variant_name} into {ICONS_DIR}")


if __name__ == "__main__":
    chosen = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_VARIANT
    export_active_icons(chosen)
