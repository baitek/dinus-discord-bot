from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

CATALOG_RELATIVE_PATH = Path("data/catalog.json")
REPORT_RELATIVE_PATH = Path("data/missing_images.txt")
IMAGE_DIRECTORY = Path("assets/dinosaurs")
ALLOWED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 1_048_576
MAX_FACT_LENGTH = 600
MAX_DISPLAY_NAME_LENGTH = 120
MAX_CREDIT_LINE_LENGTH = 256
MAX_BASIC_DATA_LENGTH = 120
STATUSES = ("draft", "needs_image", "excluded", "ready")
BASIC_DATA_FIELDS = ("time", "length", "height", "weight", "diet")
_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CatalogError(ValueError):
    """Raised when the content catalog or its generated report is invalid."""

    def __init__(self, errors: str | list[str]) -> None:
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("\n".join(self.errors))


@dataclass(frozen=True, slots=True)
class ImageCredit:
    file: str
    author: str
    license: str
    license_url: str
    source_url: str


@dataclass(frozen=True, slots=True)
class BasicData:
    time: str
    length: str
    weight: str
    diet: str
    height: str | None = None


@dataclass(frozen=True, slots=True)
class Fact:
    id: str
    source_name: str
    display_name: str
    fact_pl: str
    basic_data: BasicData
    image: ImageCredit


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    id: str
    source_name: str
    status: str
    display_name: str | None = None
    fact_pl: str | None = None
    basic_data: BasicData | None = None
    image: ImageCredit | None = None
    excluded_reason: str | None = None


@dataclass(frozen=True, slots=True)
class Catalog:
    source_url: str
    entries: tuple[CatalogEntry, ...]

    @property
    def ready_facts(self) -> tuple[Fact, ...]:
        facts: list[Fact] = []
        for entry in self.entries:
            if entry.status != "ready":
                continue
            if (
                entry.display_name is None
                or entry.fact_pl is None
                or entry.basic_data is None
                or entry.image is None
            ):
                raise CatalogError(f"Ready entry {entry.id!r} is missing content")
            facts.append(
                Fact(
                    id=entry.id,
                    source_name=entry.source_name,
                    display_name=entry.display_name,
                    fact_pl=entry.fact_pl,
                    basic_data=entry.basic_data,
                    image=entry.image,
                )
            )
        return tuple(facts)

    def counts(self) -> dict[str, int]:
        result = {status: 0 for status in STATUSES}
        for entry in self.entries:
            result[entry.status] += 1
        return result


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_http_url(value: Any) -> bool:
    if not isinstance(value, str) or value != value.strip():
        return False
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _parse_image(
    raw: Any,
    entry_id: str,
    root: Path,
    errors: list[str],
) -> ImageCredit | None:
    prefix = f"Entry {entry_id!r}: image"
    if not isinstance(raw, dict):
        errors.append(f"{prefix} must be an object")
        return None

    required = ("file", "author", "license", "license_url", "source_url")
    missing = [key for key in required if not _is_non_empty_string(raw.get(key))]
    if missing:
        errors.append(f"{prefix} is missing non-empty fields: {', '.join(missing)}")
        return None

    file_value = raw["file"].strip()
    author = raw["author"].strip()
    license_name = raw["license"].strip()
    license_url = raw["license_url"].strip()
    source_url = raw["source_url"].strip()

    image_path = Path(file_value)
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

    if not _is_http_url(license_url):
        errors.append(f"{prefix}.license_url must be an http(s) URL")
    if not _is_http_url(source_url):
        errors.append(f"{prefix}.source_url must be an http(s) URL")

    credit_line = f"Ilustracja: {author} · {license_name}"
    if len(credit_line) > MAX_CREDIT_LINE_LENGTH:
        errors.append(f"{prefix} credit line is too long ({len(credit_line)} characters)")

    if errors:
        return None
    return ImageCredit(
        file=image_path.as_posix(),
        author=author,
        license=license_name,
        license_url=license_url,
        source_url=source_url,
    )


def _parse_basic_data(raw: Any, entry_id: str, errors: list[str]) -> BasicData | None:
    prefix = f"Entry {entry_id!r}: basic_data"
    if not isinstance(raw, dict):
        errors.append(f"{prefix} must be an object")
        return None

    error_count = len(errors)
    allowed = set(BASIC_DATA_FIELDS)
    unknown = sorted(set(raw) - allowed)
    if unknown:
        errors.append(f"{prefix} has unknown fields: {', '.join(unknown)}")
    missing = [field for field in BASIC_DATA_FIELDS if field not in raw]
    if missing:
        errors.append(f"{prefix} is missing fields: {', '.join(missing)}")
        return None

    cleaned: dict[str, str | None] = {}
    for field in BASIC_DATA_FIELDS:
        value = raw[field]
        if field == "height":
            if value is not None and not _is_non_empty_string(value):
                errors.append(f"{prefix}.height must be a non-empty string or null")
                cleaned[field] = None
            else:
                cleaned[field] = value.strip() if isinstance(value, str) else None
        elif not _is_non_empty_string(value):
            errors.append(f"{prefix}.{field} must be a non-empty string")
            cleaned[field] = None
        else:
            cleaned[field] = value.strip()

        cleaned_value = cleaned[field]
        if isinstance(cleaned_value, str) and len(cleaned_value) > MAX_BASIC_DATA_LENGTH:
            errors.append(f"{prefix}.{field} exceeds {MAX_BASIC_DATA_LENGTH} characters")

    if len(errors) > error_count:
        return None
    return BasicData(
        time=str(cleaned["time"]),
        length=str(cleaned["length"]),
        height=cleaned["height"],
        weight=str(cleaned["weight"]),
        diet=str(cleaned["diet"]),
    )


def _parse_entry(raw: Any, root: Path) -> tuple[CatalogEntry | None, list[str]]:
    errors: list[str] = []
    if not isinstance(raw, dict):
        return None, ["Catalog entry must be an object"]

    entry_id = raw.get("id")
    if not isinstance(entry_id, str) or not _ID_PATTERN.fullmatch(entry_id):
        return None, [f"Catalog entry has an invalid id: {entry_id!r}"]
    prefix = f"Entry {entry_id!r}"

    source_name = raw.get("source_name")
    if not _is_non_empty_string(source_name):
        errors.append(f"{prefix}: source_name must be a non-empty string")

    status = raw.get("status")
    if status not in STATUSES:
        errors.append(f"{prefix}: status must be one of {', '.join(STATUSES)}")
        return None, errors

    display_name = raw.get("display_name")
    fact_pl = raw.get("fact_pl")
    basic_data_raw = raw.get("basic_data")
    excluded_reason = raw.get("excluded_reason")
    image_raw = raw.get("image")

    if display_name is not None and not _is_non_empty_string(display_name):
        errors.append(f"{prefix}: display_name must be a non-empty string or null")
        display_name = None
    if fact_pl is not None and not _is_non_empty_string(fact_pl):
        errors.append(f"{prefix}: fact_pl must be a non-empty string or null")
        fact_pl = None
    if excluded_reason is not None and not _is_non_empty_string(excluded_reason):
        errors.append(f"{prefix}: excluded_reason must be a non-empty string or null")
        excluded_reason = None

    image: ImageCredit | None = None
    if image_raw is not None:
        image = _parse_image(image_raw, entry_id, root, errors)

    basic_data: BasicData | None = None
    if basic_data_raw is not None:
        basic_data = _parse_basic_data(basic_data_raw, entry_id, errors)

    if status == "ready":
        if display_name is None:
            errors.append(f"{prefix}: display_name is required for ready entries")
        if fact_pl is None:
            errors.append(f"{prefix}: fact_pl is required for ready entries")
        if basic_data_raw is None:
            errors.append(f"{prefix}: basic_data is required for ready entries")
        if image_raw is None:
            errors.append(f"{prefix}: image is required for ready entries")
        if excluded_reason is not None:
            errors.append(f"{prefix}: excluded_reason is not allowed on ready entries")
    elif status == "needs_image":
        if display_name is None:
            errors.append(f"{prefix}: display_name is required for needs_image entries")
        if fact_pl is None:
            errors.append(f"{prefix}: fact_pl is required for needs_image entries")
        if basic_data_raw is not None:
            errors.append(f"{prefix}: basic_data must be null for needs_image entries")
        if image_raw is not None:
            errors.append(f"{prefix}: image must be null for needs_image entries")
        if excluded_reason is not None:
            errors.append(f"{prefix}: excluded_reason is not allowed on needs_image entries")
    elif status == "draft":
        if basic_data_raw is not None:
            errors.append(f"{prefix}: basic_data must be null for draft entries")
        if image_raw is not None:
            errors.append(f"{prefix}: image must be null for draft entries")
    elif status == "excluded":
        if excluded_reason is None:
            errors.append(f"{prefix}: excluded_reason is required for excluded entries")
        if basic_data_raw is not None:
            errors.append(f"{prefix}: basic_data must be null for excluded entries")
        if image_raw is not None:
            errors.append(f"{prefix}: image must be null for excluded entries")

    if display_name is not None and len(display_name) > MAX_DISPLAY_NAME_LENGTH:
        errors.append(f"{prefix}: display_name exceeds {MAX_DISPLAY_NAME_LENGTH} characters")
    if fact_pl is not None and len(fact_pl) > MAX_FACT_LENGTH:
        errors.append(f"{prefix}: fact_pl exceeds {MAX_FACT_LENGTH} characters")

    if errors:
        return None, errors
    return (
        CatalogEntry(
            id=entry_id,
            source_name=source_name.strip(),
            status=status,
            display_name=display_name.strip() if isinstance(display_name, str) else None,
            fact_pl=fact_pl.strip() if isinstance(fact_pl, str) else None,
            basic_data=basic_data,
            image=image,
            excluded_reason=excluded_reason.strip() if isinstance(excluded_reason, str) else None,
        ),
        [],
    )


def load_catalog(root: Path) -> Catalog:
    catalog_path = Path(root) / CATALOG_RELATIVE_PATH
    try:
        raw_text = catalog_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise CatalogError(f"Catalog file not found: {catalog_path}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise CatalogError(f"Could not read catalog {catalog_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CatalogError(f"Catalog {catalog_path} is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise CatalogError(f"Catalog {catalog_path} must contain a JSON object")
    if data.get("schema_version") != 1:
        raise CatalogError(f"Catalog {catalog_path} must have schema_version 1")
    if not _is_http_url(data.get("source_url")):
        raise CatalogError(f"Catalog {catalog_path} must have an http(s) source_url")
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        raise CatalogError(f"Catalog {catalog_path} must have an entries list")

    errors: list[str] = []
    entries: list[CatalogEntry] = []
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
        if entry_errors:
            errors.extend(f"entries[{index}]: {message}" for message in entry_errors)
        entries.append(entry)

    if errors:
        raise CatalogError(errors)
    return Catalog(source_url=str(data["source_url"]), entries=tuple(entries))


def render_missing_report(catalog: Catalog) -> str:
    lines = [
        "Dinosaurs without an image",
        "Generated from data/catalog.json. Do not edit by hand; run scripts/update_missing_report.py.",
        "",
    ]
    for status in ("needs_image", "draft"):
        matching = sorted(
            (entry for entry in catalog.entries if entry.status == status and entry.image is None),
            key=lambda entry: (entry.source_name.casefold(), entry.id),
        )
        lines.append(f"{status} ({len(matching)})")
        if matching:
            lines.extend(f"- {entry.source_name} ({entry.id})" for entry in matching)
        else:
            lines.append("- (none)")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def check_content(root: Path) -> Catalog:
    catalog = load_catalog(root)
    report_path = Path(root) / REPORT_RELATIVE_PATH
    try:
        actual_report = report_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise CatalogError(
            f"Missing image report not found: {report_path}. Run scripts/update_missing_report.py."
        ) from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise CatalogError(f"Could not read image report {report_path}: {exc}") from exc

    if actual_report != render_missing_report(catalog):
        raise CatalogError(
            f"{REPORT_RELATIVE_PATH.as_posix()} is out of date. Run scripts/update_missing_report.py."
        )
    return catalog
