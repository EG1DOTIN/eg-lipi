"""Translation package models, index parsing, sentence splitting, and safe zip extraction."""

from __future__ import annotations

import json
import os
import re
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path

from eg_lipi.net import validate_https_url

_LANG_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
MAX_MODEL_ARCHIVE_BYTES = 500 * 1024 * 1024
MAX_EXTRACTED_BYTES = 1500 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 500


@dataclass(frozen=True, slots=True)
class AvailablePackage:
    """Language pair available for on-demand download from the Argos index."""

    code: str
    from_code: str
    from_name: str
    to_code: str
    to_name: str
    package_version: str
    download_url: str

    @property
    def label(self) -> str:
        return f"{self.from_name} ({self.from_code}) → {self.to_name} ({self.to_code})"


@dataclass(frozen=True, slots=True)
class InstalledPackage:
    """Locally installed offline translation model."""

    code: str
    from_code: str
    from_name: str
    to_code: str
    to_name: str
    package_version: str
    target_prefix: str
    package_dir: Path

    @property
    def label(self) -> str:
        return f"{self.from_name} ({self.from_code}) → {self.to_name} ({self.to_code})"


def validate_lang_code(code: str) -> str:
    """Validate language codes to prevent filesystem traversal via metadata."""
    cleaned = str(code).strip()
    if not _LANG_CODE_RE.match(cleaned):
        raise ValueError(f"Invalid language code: {code!r}")
    return cleaned


def split_sentences(text: str) -> list[str]:
    """Split text into sentences/lines offline without heavy NLP dependencies."""
    lines = text.splitlines(keepends=True)
    if not lines:
        return []

    chunks: list[str] = []
    pattern = re.compile(r"(?<=[.!?।॥])\s+")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            chunks.append(line)
            continue
        chunks.extend(p for p in pattern.split(stripped) if p)
    return chunks


def _version_key(ver: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.split(r"[^0-9]+", ver) if part)


def parse_package_index(raw_json: str) -> list[AvailablePackage]:
    """Parse Argos index JSON into deduplicated HTTPS-only AvailablePackage entries."""
    items = json.loads(raw_json)
    if not isinstance(items, list):
        raise ValueError("Package index JSON must be a list.")

    best_by_pair: dict[tuple[str, str], AvailablePackage] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            from_code = validate_lang_code(str(item.get("from_code", "")))
            to_code = validate_lang_code(str(item.get("to_code", "")))
        except ValueError:
            continue

        https_links = []
        for raw_link in item.get("links", []):
            if isinstance(raw_link, str):
                try:
                    https_links.append(validate_https_url(raw_link))
                except ValueError:
                    continue
        if not https_links:
            continue

        pkg = AvailablePackage(
            code=str(item.get("code") or f"translate-{from_code}_{to_code}"),
            from_code=from_code,
            from_name=str(item.get("from_name") or from_code),
            to_code=to_code,
            to_name=str(item.get("to_name") or to_code),
            package_version=str(item.get("package_version") or "1.0"),
            download_url=https_links[0],
        )
        pair = (from_code, to_code)
        prev = best_by_pair.get(pair)
        if prev is None or _version_key(pkg.package_version) > _version_key(prev.package_version):
            best_by_pair[pair] = pkg

    return sorted(best_by_pair.values(), key=lambda p: (p.from_name.lower(), p.to_name.lower()))


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Safely extract an .argosmodel archive guarding against zip-slip, symlinks, and zip bombs."""
    dest_resolved = dest_dir.resolve()
    total_uncompressed = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        members = zf.infolist()
        if len(members) > MAX_ARCHIVE_MEMBERS:
            raise ValueError(f"Archive contains too many entries ({len(members)} > {MAX_ARCHIVE_MEMBERS}).")

        for member in members:
            mode = (member.external_attr >> 16) & 0o170000
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symlink entries are not permitted in language packs: {member.filename}")
            if member.file_size < 0:
                raise ValueError(f"Invalid member size for {member.filename}")
            total_uncompressed += member.file_size
            if total_uncompressed > MAX_EXTRACTED_BYTES:
                raise ValueError("Archive exceeds maximum uncompressed size limit.")

            member_path = (dest_resolved / member.filename).resolve()
            if not str(member_path).startswith(str(dest_resolved) + os.sep) and member_path != dest_resolved:
                raise ValueError(f"Unsafe archive entry path: {member.filename}")

        zf.extractall(dest_resolved)

    if (dest_resolved / "metadata.json").is_file():
        return dest_resolved

    for child in dest_resolved.iterdir():
        if child.is_dir() and (child / "metadata.json").is_file():
            return child

    raise FileNotFoundError("Downloaded language pack is missing metadata.json.")
