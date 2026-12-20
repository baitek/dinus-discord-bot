from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

DAILY_SCHEMA_VERSION = 2
LEGACY_DAILY_SCHEMA_VERSION = 1
DAILY_FILENAME = "daily.json"
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DailyClaimError(ValueError):
    """Raised when persisted daily claim state is invalid."""


@dataclass(slots=True)
class DailyClaims:
    path: Path
    date: str = ""
    claims: dict[str, list[str]] = field(default_factory=dict)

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

        if not isinstance(raw, dict):
            raise DailyClaimError(f"Daily state {path} has an unsupported format")
        schema_version = raw.get("schema_version")
        if schema_version not in (LEGACY_DAILY_SCHEMA_VERSION, DAILY_SCHEMA_VERSION):
            raise DailyClaimError(f"Daily state {path} has an unsupported format")
        date = raw.get("date")
        if not isinstance(date, str) or not _DATE_PATTERN.fullmatch(date):
            raise DailyClaimError(f"Daily state {path} has an invalid date")
        raw_claims = raw.get("claims")
        if not isinstance(raw_claims, dict):
            raise DailyClaimError(f"Daily state {path} has an invalid claims map")

        claims: dict[str, list[str]] = {}
        for user_id, fact_ids in raw_claims.items():
            if not isinstance(user_id, str) or not user_id:
                raise DailyClaimError(f"Daily state {path} has an invalid claims map")
            if schema_version == LEGACY_DAILY_SCHEMA_VERSION:
                if not isinstance(fact_ids, str) or not fact_ids:
                    raise DailyClaimError(f"Daily state {path} has an invalid claims map")
                claims[user_id] = [fact_ids]
                continue
            if (
                not isinstance(fact_ids, list)
                or not fact_ids
                or not all(isinstance(fact_id, str) and fact_id for fact_id in fact_ids)
            ):
                raise DailyClaimError(f"Daily state {path} has an invalid claims map")
            claims[user_id] = list(fact_ids)

        return cls(path=path, date=date, claims=claims)

    def claimed_facts(self, date: str, user_id: int | str) -> tuple[str, ...]:
        if self.date != date:
            return ()
        return tuple(self.claims.get(str(user_id), ()))

    def record(self, date: str, user_id: int | str, fact_id: str) -> None:
        if not _DATE_PATTERN.fullmatch(date):
            raise DailyClaimError(f"Invalid claim date: {date!r}")
        if not fact_id:
            raise DailyClaimError("Fact id must not be empty")
        if self.date != date:
            self.date = date
            self.claims = {}
        self.claims.setdefault(str(user_id), []).append(fact_id)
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
