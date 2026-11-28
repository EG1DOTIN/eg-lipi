"""Secure HTTPS-only network download helpers with size limits and atomic writes."""

from __future__ import annotations

import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from eg_lipi.version import __version__

USER_AGENT = f"EG-Lipi/{__version__}"
DEFAULT_MAX_BYTES = 512 * 1024 * 1024  # 512 MiB upper bound


def validate_https_url(url: str) -> str:
    """Validate that a download URL uses HTTPS and includes a network host."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError(f"Only HTTPS URLs with a valid host are permitted: {url!r}")
    return url.strip()


def fetch_https_text(
    url: str,
    timeout: int = 20,
    max_bytes: int = 10 * 1024 * 1024,
) -> str:
    """Fetch a UTF-8 text payload over HTTPS with an upper size limit."""
    safe_url = validate_https_url(url)
    req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
    chunks: list[bytes] = []
    downloaded = 0

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            downloaded += len(chunk)
            if downloaded > max_bytes:
                raise ValueError(f"Response exceeded maximum allowed size ({max_bytes} bytes).")
            chunks.append(chunk)

    return b"".join(chunks).decode("utf-8")


def download_https_file(
    url: str,
    dest: Path,
    timeout: int = 120,
    max_bytes: int = DEFAULT_MAX_BYTES,
    progress_cb: Callable[[int, int], None] | None = None,
) -> Path:
    """Stream an HTTPS download to a temporary file and atomically replace `dest`."""
    safe_url = validate_https_url(url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.part")

    req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
    downloaded = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp_path.open("wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            if total > max_bytes:
                raise ValueError(f"Remote file too large ({total} > {max_bytes} bytes).")
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                downloaded += len(chunk)
                if downloaded > max_bytes:
                    raise ValueError(f"Download exceeded maximum allowed size ({max_bytes} bytes).")
                out.write(chunk)
                if progress_cb:
                    progress_cb(downloaded, total)
        tmp_path.replace(dest)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    return dest
