from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

DAILY_SCHEMA_VERSION = 1
DAILY_FILENAME = "daily.json"
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DailyClaimError(ValueError):
    """Raised when persisted daily claim state is invalid."""


@dataclass(slots=True)
class DailyClaims:
    path: Path
    date: str = ""
    claims: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, state_dir: Path) -> DailyClaims:
        directory = Path(state_dir)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / DAILY_FILENAME
        if not path.exists():
            return cls(path=path)

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DailyClaimError(f"Could not read daily state {path}: {exc}") from exc

        if not isinstance(raw, dict) or raw.get("schema_version") != DAILY_SCHEMA_VERSION:
            raise DailyClaimError(f"Daily state {path} has an unsupported format")
        date = raw.get("date")
        if not isinstance(date, str) or not _DATE_PATTERN.fullmatch(date):
            raise DailyClaimError(f"Daily state {path} has an invalid date")
        claims = raw.get("claims")
        if not isinstance(claims, dict) or not all(
            isinstance(user_id, str) and user_id and isinstance(fact_id, str) and fact_id
            for user_id, fact_id in claims.items()
        ):
            raise DailyClaimError(f"Daily state {path} has an invalid claims map")

        return cls(path=path, date=date, claims=dict(claims))

    def claimed_fact(self, date: str, user_id: int | str) -> str | None:
        if self.date != date:
            return None
        return self.claims.get(str(user_id))

    def record(self, date: str, user_id: int | str, fact_id: str) -> None:
        if not _DATE_PATTERN.fullmatch(date):
            raise DailyClaimError(f"Invalid claim date: {date!r}")
        if not fact_id:
            raise DailyClaimError("Fact id must not be empty")
        if self.date != date:
            self.date = date
            self.claims = {}
        key = str(user_id)
        if key in self.claims:
            raise DailyClaimError(f"User {key} already claimed a fact for {date}")
        self.claims[key] = fact_id
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {
            "schema_version": DAILY_SCHEMA_VERSION,
            "date": self.date,
            "claims": self.claims,
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        fd, temp_name = tempfile.mkstemp(prefix=f".{DAILY_FILENAME}.", suffix=".tmp", dir=self.path.parent)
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
