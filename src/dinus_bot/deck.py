from __future__ import annotations

import json
import os
import random
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

DECK_SCHEMA_VERSION = 1
DECK_FILENAME = "deck.json"


class DeckError(ValueError):
    """Raised when persisted deck state is invalid."""


@dataclass(slots=True)
class FactDeck:
    path: Path
    remaining: list[str]
    rng: random.Random

    @classmethod
    def load(cls, state_dir: Path, rng: random.Random | None = None) -> FactDeck:
        directory = Path(state_dir)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / DECK_FILENAME
        if not path.exists():
            return cls(path=path, remaining=[], rng=rng or random.Random())

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DeckError(f"Could not read deck state {path}: {exc}") from exc

        if not isinstance(raw, dict) or raw.get("schema_version") != DECK_SCHEMA_VERSION:
            raise DeckError(f"Deck state {path} has an unsupported format")
        raw_remaining = raw.get("remaining")
        if not isinstance(raw_remaining, list) or not all(
            isinstance(item, str) and item for item in raw_remaining
        ):
            raise DeckError(f"Deck state {path} has an invalid remaining list")

        deduped = list(dict.fromkeys(raw_remaining))
        return cls(path=path, remaining=deduped, rng=rng or random.Random())

    def draw(self, available_ids: Iterable[str]) -> str:
        available = sorted(set(available_ids))
        if not available:
            raise DeckError("Cannot draw from an empty deck: there are no ready facts")

        available_set = set(available)
        self.remaining = [fact_id for fact_id in dict.fromkeys(self.remaining) if fact_id in available_set]

        if not self.remaining:
            self.remaining = list(available)
            self.rng.shuffle(self.remaining)
            if not self.remaining:
                raise DeckError("Cannot draw from an empty deck: there are no ready facts")

        fact_id = self.remaining.pop(0)
        self._save()
        return fact_id

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {
            "schema_version": DECK_SCHEMA_VERSION,
            "remaining": self.remaining,
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        fd, temp_name = tempfile.mkstemp(prefix=f".{DECK_FILENAME}.", suffix=".tmp", dir=self.path.parent)
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_path, 0o600)
            os.replace(temp_path, self.path)
        finally:
            if temp_path.exists():
                temp_path.unlink()
