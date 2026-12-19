from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

SOURCE_URL = (
    "https://raw.githubusercontent.com/shultztom/dinosaur-fact-api/refs/heads/main/List%20of%20Dinosaurs.txt"
)
SCHEMA_VERSION = 1

_LETTER_LINE = re.compile(r"^[A-Z]$")
_SECTION_LINE = re.compile(r"^[A-Z](?: to [A-Z])? Dinosaurs$")
_ENTRY_LINE = re.compile(r"^(?P<name>[^-]+?)\s+[-\u2013\u2014]\s+(?P<fact>.+)$")

# Several upstream lines do not contain the usual separator between the name
# and the fact. Other lines attach a dash to the fact.
_MALFORMED_PREFIXES = (
    ("Cryolophosaurus -", "Cryolophosaurus"),
    ("Daemonosauru 0s ", "Daemonosaurus"),
    ("Kukufeldia ", "Kukufeldia"),
    ("Limaysaurus ", "Limaysaurus"),
    ("Linhevenato -r ", "Linhevenator"),
    ("Talenkauen ", "Talenkauen"),
    ("Tianyulong  -", "Tianyulong"),
)


@dataclass(frozen=True, slots=True)
class SourceEntry:
    id: str
    source_name: str
    source_fact: str


@dataclass(frozen=True, slots=True)
class ImportSummary:
    parsed: int
    added: int
    preserved: int


def slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    if not slug:
        raise ValueError(f"Cannot create an id from source name {name!r}")
    return slug


def _normalize_malformed(line: str) -> tuple[str, str] | None:
    for prefix, corrected_name in _MALFORMED_PREFIXES:
        if line.startswith(prefix):
            fact = line[len(prefix) :].strip()
            if not fact:
                raise ValueError(f"Malformed source line has no fact: {line!r}")
            return corrected_name, fact
    return None


def parse_source(text: str) -> list[SourceEntry]:
    entries: list[SourceEntry] = []
    seen_ids: set[str] = set()

    for raw_line in text.splitlines():
        line = raw_line.replace("\ufeff", "").strip()
        if not line or _LETTER_LINE.match(line) or _SECTION_LINE.match(line):
            continue

        malformed = _normalize_malformed(line)
        if malformed is not None:
            name, fact = malformed
        else:
            match = _ENTRY_LINE.match(line)
            if match is None:
                # Alphabet section introduction paragraphs do not contain facts.
                continue
            name = " ".join(match.group("name").split())
            fact = match.group("fact").strip()

        if not name or not fact:
            raise ValueError(f"Invalid source line: {line!r}")

        entry_id = slugify(name)
        if entry_id in seen_ids:
            raise ValueError(f"Duplicate source entry for id {entry_id!r}: {name!r}")
        seen_ids.add(entry_id)
        entries.append(SourceEntry(id=entry_id, source_name=name, source_fact=fact))

    if not entries:
        raise ValueError("No dinosaur entries were parsed from the source text")
    return entries


def _draft_entry(entry: SourceEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "source_name": entry.source_name,
        "status": "draft",
        "display_name": None,
        "fact_pl": None,
        "basic_data": None,
        "image": None,
        "excluded_reason": None,
    }


def merge_catalog(
    existing: dict[str, Any] | None,
    parsed: Sequence[SourceEntry],
    source_url: str = SOURCE_URL,
) -> tuple[dict[str, Any], ImportSummary]:
    if existing is None:
        raw_entries: list[Any] = []
    else:
        if not isinstance(existing, dict) or not isinstance(existing.get("entries"), list):
            raise ValueError("Existing catalog must be an object with an entries list")
        raw_entries = list(existing["entries"])

    by_id: dict[str, dict[str, Any]] = {}
    for raw in raw_entries:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            raise ValueError("Existing catalog contains an entry without a string id")
        if raw["id"] in by_id:
            raise ValueError(f"Existing catalog contains duplicate id {raw['id']!r}")
        by_id[raw["id"]] = raw

    added = 0
    preserved = 0
    for entry in parsed:
        current = by_id.get(entry.id)
        if current is not None:
            current_name = current.get("source_name")
            if isinstance(current_name, str) and current_name.casefold() != entry.source_name.casefold():
                raise ValueError(
                    f"Source id collision for {entry.id!r}: {current_name!r} vs {entry.source_name!r}"
                )
            preserved += 1
            continue
        raw_entry = _draft_entry(entry)
        by_id[entry.id] = raw_entry
        raw_entries.append(raw_entry)
        added += 1

    if existing is None:
        source_value = source_url
    else:
        source_value = existing.get("source_url") or source_url
        if not isinstance(source_value, str):
            raise ValueError("Existing catalog source_url must be a string")

    catalog = {
        "schema_version": SCHEMA_VERSION,
        "source_url": source_value,
        "entries": raw_entries,
    }
    return catalog, ImportSummary(parsed=len(parsed), added=added, preserved=preserved)
