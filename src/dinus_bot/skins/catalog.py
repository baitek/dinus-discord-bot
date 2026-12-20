from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

CATALOG_RELATIVE_PATH = Path("data/skins/catalog.json")
IMAGE_DIRECTORY = Path("assets/skins")
ALLOWED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 1_048_576
MAX_NAME_LENGTH = 120
MAX_EDITION_LENGTH = 80
_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class SkinCatalogError(ValueError):
    """Raised when the Valorant skin catalog or its images are invalid."""

    def __init__(self, errors: str | list[str]) -> None:
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("\n".join(self.errors))


@dataclass(frozen=True, slots=True)
class SkinImage:
    file: str
    source_url: str


@dataclass(frozen=True, slots=True)
class Skin:
    id: str
    display_name: str
    release_date: date | None
    edition: str | None
    image: SkinImage


@dataclass(frozen=True, slots=True)
class SkinCatalog:
    release_dates_source_url: str
    entries: tuple[Skin, ...]

    @property
    def count(self) -> int:
        return len(self.entries)


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_http_url(value: Any) -> bool:
    if not isinstance(value, str) or value != value.strip():
        return False
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _parse_image(raw: Any, entry_id: str, root: Path, errors: list[str]) -> SkinImage | None:
    prefix = f"Skin {entry_id!r}: image"
    if not isinstance(raw, dict):
        errors.append(f"{prefix} must be an object")
        return None

    error_count = len(errors)
    file_value = raw.get("file")
    source_url = raw.get("source_url")
    if not _is_non_empty_string(file_value):
        errors.append(f"{prefix}.file must be a non-empty string")
    if not _is_http_url(source_url):
        errors.append(f"{prefix}.source_url must be an http(s) URL")
    if not _is_non_empty_string(file_value):
        return None

    image_path = Path(str(file_value).strip())
    if image_path.is_absolute() or ".." in image_path.parts:
        errors.append(f"{prefix}.file must be a relative path inside the repository")
    elif image_path.parts[: len(IMAGE_DIRECTORY.parts)] != IMAGE_DIRECTORY.parts:
        errors.append(f"{prefix}.file must be under {IMAGE_DIRECTORY.as_posix()}/")
    elif image_path.suffix.lower() not in ALLOWED_IMAGE_SUFFIXES:
        allowed = ", ".join(sorted(ALLOWED_IMAGE_SUFFIXES))
        errors.append(f"{prefix}.file must use one of these extensions: {allowed}")
    else:
        resolved_root = root.resolve()
        resolved_image = (root / image_path).resolve()
        try:
            resolved_image.relative_to(resolved_root)
        except ValueError:
            errors.append(f"{prefix}.file resolves outside the repository")
        else:
            if not resolved_image.is_file():
                errors.append(f"{prefix}.file does not exist: {file_value}")
            else:
                size = resolved_image.stat().st_size
                if size == 0:
                    errors.append(f"{prefix}.file is empty: {file_value}")
                elif size > MAX_IMAGE_BYTES:
                    errors.append(
                        f"{prefix}.file is too large ({size} bytes, limit {MAX_IMAGE_BYTES}): {file_value}"
                    )

    if len(errors) > error_count:
        return None
    return SkinImage(file=image_path.as_posix(), source_url=str(source_url))


def _parse_entry(raw: Any, root: Path) -> tuple[Skin | None, list[str]]:
    errors: list[str] = []
    if not isinstance(raw, dict):
        return None, ["Catalog entry must be an object"]

    entry_id = raw.get("id")
    if not isinstance(entry_id, str) or not _ID_PATTERN.fullmatch(entry_id):
        return None, [f"Catalog entry has an invalid id: {entry_id!r}"]
    prefix = f"Skin {entry_id!r}"

    display_name = raw.get("display_name")
    if not _is_non_empty_string(display_name):
        errors.append(f"{prefix}: display_name must be a non-empty string")
        display_name = None
    elif len(str(display_name).strip()) > MAX_NAME_LENGTH:
        errors.append(f"{prefix}: display_name exceeds {MAX_NAME_LENGTH} characters")

    release_date_value = raw.get("release_date")
    release_date: date | None = None
    if release_date_value is not None:
        if not isinstance(release_date_value, str) or not _DATE_PATTERN.fullmatch(release_date_value):
            errors.append(f"{prefix}: release_date must be an ISO date (YYYY-MM-DD) or null")
        else:
            try:
                release_date = date.fromisoformat(release_date_value)
            except ValueError:
                errors.append(f"{prefix}: release_date must be a valid calendar date or null")

    edition_value = raw.get("edition")
    edition: str | None = None
    if edition_value is not None:
        if not _is_non_empty_string(edition_value):
            errors.append(f"{prefix}: edition must be a non-empty string or null")
        else:
            edition = str(edition_value).strip()
            if len(edition) > MAX_EDITION_LENGTH:
                errors.append(f"{prefix}: edition exceeds {MAX_EDITION_LENGTH} characters")

    image = _parse_image(raw.get("image"), entry_id, root, errors)
    if errors or image is None:
        return None, errors
    return (
        Skin(
            id=entry_id,
            display_name=str(display_name).strip(),
            release_date=release_date,
            edition=edition,
            image=image,
        ),
        [],
    )


def load_skin_catalog(root: Path) -> SkinCatalog:
    catalog_path = Path(root) / CATALOG_RELATIVE_PATH
    try:
        raw_text = catalog_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SkinCatalogError(f"Skin catalog not found: {catalog_path}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise SkinCatalogError(f"Could not read skin catalog {catalog_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SkinCatalogError(f"Skin catalog {catalog_path} is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise SkinCatalogError(f"Skin catalog {catalog_path} must contain a JSON object")
    if data.get("schema_version") != 1:
        raise SkinCatalogError(f"Skin catalog {catalog_path} must have schema_version 1")
    source_url = data.get("release_dates_source_url")
    if not _is_http_url(source_url):
        raise SkinCatalogError(f"Skin catalog {catalog_path} must have an http(s) release_dates_source_url")
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        raise SkinCatalogError(f"Skin catalog {catalog_path} must have an entries list")

    errors: list[str] = []
    entries: list[Skin] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_entries):
        entry, entry_errors = _parse_entry(raw, Path(root))
        if entry is None:
            errors.extend(f"entries[{index}]: {message}" for message in entry_errors)
            continue
        if entry.id in seen_ids:
            errors.append(f"entries[{index}]: duplicate id {entry.id!r}")
            continue
        seen_ids.add(entry.id)
        entries.append(entry)

    if errors:
        raise SkinCatalogError(errors)
    return SkinCatalog(release_dates_source_url=str(source_url), entries=tuple(entries))


def check_skin_content(root: Path) -> SkinCatalog:
    catalog = load_skin_catalog(root)
    if not catalog.entries:
        raise SkinCatalogError(f"Skin catalog {Path(root) / CATALOG_RELATIVE_PATH} has no skins")
    return catalog
