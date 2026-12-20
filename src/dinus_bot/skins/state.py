from __future__ import annotations

import json
import os
import random
import re
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

SKIN_DECK_SCHEMA_VERSION = 1
SKIN_DAILY_SCHEMA_VERSION = 2
LEGACY_SKIN_DAILY_SCHEMA_VERSION = 1
SKIN_DECK_FILENAME = "skin_deck.json"
SKIN_DAILY_FILENAME = "skin_daily.json"
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class SkinStateError(ValueError):
    """Raised when persisted Valorant skin state is invalid."""


@dataclass(slots=True)
class SkinDeck:
    path: Path
    remaining: list[str]
    rng: random.Random

    @classmethod
    def load(cls, state_dir: Path, rng: random.Random | None = None) -> SkinDeck:
        directory = Path(state_dir)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / SKIN_DECK_FILENAME
        if not path.exists():
            return cls(path=path, remaining=[], rng=rng or random.Random())

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SkinStateError(f"Could not read skin deck state {path}: {exc}") from exc

        if not isinstance(raw, dict) or raw.get("schema_version") != SKIN_DECK_SCHEMA_VERSION:
            raise SkinStateError(f"Skin deck state {path} has an unsupported format")
        raw_remaining = raw.get("remaining")
        if not isinstance(raw_remaining, list) or not all(
            isinstance(item, str) and item for item in raw_remaining
        ):
            raise SkinStateError(f"Skin deck state {path} has an invalid remaining list")

        deduped = list(dict.fromkeys(raw_remaining))
        return cls(path=path, remaining=deduped, rng=rng or random.Random())

    def draw(self, available_ids: Iterable[str]) -> str:
        available = sorted(set(available_ids))
        if not available:
            raise SkinStateError("Cannot draw from an empty skin deck: there are no ready skins")

        available_set = set(available)
        self.remaining = [skin_id for skin_id in dict.fromkeys(self.remaining) if skin_id in available_set]

        if not self.remaining:
            self.remaining = list(available)
            self.rng.shuffle(self.remaining)
            if not self.remaining:
                raise SkinStateError("Cannot draw from an empty skin deck: there are no ready skins")

        skin_id = self.remaining.pop(0)
        self._save()
        return skin_id

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {
            "schema_version": SKIN_DECK_SCHEMA_VERSION,
            "remaining": self.remaining,
        }
        _write_private_json(self.path, payload)


@dataclass(slots=True)
class SkinClaims:
    path: Path
    date: str = ""
    claims: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, state_dir: Path) -> SkinClaims:
        directory = Path(state_dir)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / SKIN_DAILY_FILENAME
        if not path.exists():
            return cls(path=path)

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SkinStateError(f"Could not read skin daily state {path}: {exc}") from exc

        if not isinstance(raw, dict):
            raise SkinStateError(f"Skin daily state {path} has an unsupported format")
        schema_version = raw.get("schema_version")
        if schema_version not in (LEGACY_SKIN_DAILY_SCHEMA_VERSION, SKIN_DAILY_SCHEMA_VERSION):
            raise SkinStateError(f"Skin daily state {path} has an unsupported format")
        date_value = raw.get("date")
        if not isinstance(date_value, str) or not _DATE_PATTERN.fullmatch(date_value):
            raise SkinStateError(f"Skin daily state {path} has an invalid date")
        raw_claims = raw.get("claims")
        if not isinstance(raw_claims, dict):
            raise SkinStateError(f"Skin daily state {path} has an invalid claims map")

        claims: dict[str, list[str]] = {}
        for user_id, skin_ids in raw_claims.items():
            if not isinstance(user_id, str) or not user_id:
                raise SkinStateError(f"Skin daily state {path} has an invalid claims map")
            if schema_version == LEGACY_SKIN_DAILY_SCHEMA_VERSION:
                if not isinstance(skin_ids, str) or not skin_ids:
                    raise SkinStateError(f"Skin daily state {path} has an invalid claims map")
                claims[user_id] = [skin_ids]
                continue
            if (
                not isinstance(skin_ids, list)
                or not skin_ids
                or not all(isinstance(skin_id, str) and skin_id for skin_id in skin_ids)
            ):
                raise SkinStateError(f"Skin daily state {path} has an invalid claims map")
            claims[user_id] = list(skin_ids)

        return cls(path=path, date=date_value, claims=claims)

    def claimed_skins(self, date: str, user_id: int | str) -> tuple[str, ...]:
        if self.date != date:
            return ()
        return tuple(self.claims.get(str(user_id), ()))

    def record(self, date: str, user_id: int | str, skin_id: str) -> None:
        if not _DATE_PATTERN.fullmatch(date):
            raise SkinStateError(f"Invalid skin claim date: {date!r}")
        if not skin_id:
            raise SkinStateError("Skin id must not be empty")
        if self.date != date:
            self.date = date
            self.claims = {}
        self.claims.setdefault(str(user_id), []).append(skin_id)
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {
            "schema_version": SKIN_DAILY_SCHEMA_VERSION,
            "date": self.date,
            "claims": self.claims,
        }
        _write_private_json(self.path, payload)


def _write_private_json(path: Path, payload: dict[str, object]) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
