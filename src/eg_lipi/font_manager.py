"""Facade re-exporting emoji font detection and installation helpers."""

from eg_lipi.font_detector import (
    EMOJI_FONT_KEYWORDS,
    PACKAGE_MANAGERS,
    FontStatus,
    InstalledFont,
    PackageManagerInfo,
    detect_emoji_fonts,
    detect_package_manager,
    is_emoji_font_match,
    parse_fc_list_output,
)
from eg_lipi.font_installer import (
    NOTO_EMOJI_URL,
    install_system_emoji_font,
    install_user_emoji_font,
    refresh_font_cache,
)

__all__ = [
    "EMOJI_FONT_KEYWORDS",
    "FontStatus",
    "InstalledFont",
    "NOTO_EMOJI_URL",
    "PACKAGE_MANAGERS",
    "PackageManagerInfo",
    "detect_emoji_fonts",
    "detect_package_manager",
    "install_system_emoji_font",
    "install_user_emoji_font",
    "is_emoji_font_match",
    "parse_fc_list_output",
    "refresh_font_cache",
]
