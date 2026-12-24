"""Secure HTTPS-only network download helpers with size limits and atomic writes."""

from __future__ import annotations

import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from eg_lipi.version import __version__

USER_AGENT = f"eg-lipi/{__version__}"
DEFAULT_MAX_BYTES = 512 * 1024 * 1024  # 512 MiB upper bound
_OPENER_INSTALLED = False


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Ensure every HTTP redirect hop stays strictly on HTTPS with a valid host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_target = validate_https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, safe_target)


def _ensure_https_opener() -> None:
    """Install the HTTPS-only redirect handler once for urllib requests."""
    global _OPENER_INSTALLED
    if not _OPENER_INSTALLED:
        urllib.request.install_opener(urllib.request.build_opener(_HttpsOnlyRedirectHandler()))
        _OPENER_INSTALLED = True


def _parse_content_length(headers) -> int:
    """Parse Content-Length safely, returning 0 when absent or malformed."""
    if headers is None:
        return 0
    raw = headers.get("Content-Length")
    if not raw:
        return 0
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return 0
    return max(0, value)


def _verify_response_url(resp) -> None:
    """Defense-in-depth check confirming the final response URL remained HTTPS."""
    geturl = getattr(resp, "geturl", None)
    if callable(geturl):
        final_url = geturl()
        if isinstance(final_url, str) and final_url:
            validate_https_url(final_url)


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
    _ensure_https_opener()
    req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
    chunks: list[bytes] = []
    downloaded = 0

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        _verify_response_url(resp)
        total = _parse_content_length(getattr(resp, "headers", None))
        if total > max_bytes:
            raise ValueError(f"Response too large ({total} > {max_bytes} bytes).")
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
    _ensure_https_opener()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.part")

    req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
    downloaded = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp_path.open("wb") as out:
            _verify_response_url(resp)
            total = _parse_content_length(getattr(resp, "headers", None))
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
