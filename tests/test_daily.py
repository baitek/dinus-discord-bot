from __future__ import annotations

import json
from pathlib import Path

import pytest

from dinus_bot.daily import DAILY_FILENAME, DailyClaimError, DailyClaims


def test_record_and_reload_current_date(tmp_path: Path) -> None:
    claims = DailyClaims.load(tmp_path)
    assert claims.claimed_fact("2026-12-19", 111) is None

    claims.record("2026-12-19", 111, "testosaurus")
    assert claims.claimed_fact("2026-12-19", 111) == "testosaurus"
    assert claims.claimed_fact("2026-12-19", 222) is None
    assert claims.claimed_fact("2026-12-20", 111) is None

    reloaded = DailyClaims.load(tmp_path)
    assert reloaded.claimed_fact("2026-12-19", 111) == "testosaurus"
    state = json.loads((tmp_path / DAILY_FILENAME).read_text(encoding="utf-8"))
    assert state == {
        "schema_version": 1,
        "date": "2026-12-19",
        "claims": {"111": "testosaurus"},
    }


def test_new_date_clears_previous_claims(tmp_path: Path) -> None:
    claims = DailyClaims.load(tmp_path)
    claims.record("2026-12-19", 111, "alpha")

    claims.record("2026-12-20", 111, "beta")
    assert claims.claimed_fact("2026-12-19", 111) is None
    assert claims.claimed_fact("2026-12-20", 111) == "beta"
    state = json.loads((tmp_path / DAILY_FILENAME).read_text(encoding="utf-8"))
    assert state["date"] == "2026-12-20"
    assert state["claims"] == {"111": "beta"}


def test_duplicate_claim_for_same_date_is_rejected(tmp_path: Path) -> None:
    claims = DailyClaims.load(tmp_path)
    claims.record("2026-12-19", 111, "alpha")
    with pytest.raises(DailyClaimError, match="already claimed"):
        claims.record("2026-12-19", 111, "beta")


def test_invalid_record_values_are_rejected(tmp_path: Path) -> None:
    claims = DailyClaims.load(tmp_path)
    with pytest.raises(DailyClaimError, match="Invalid claim date"):
        claims.record("19-12-2026", 111, "alpha")
    with pytest.raises(DailyClaimError, match="must not be empty"):
        claims.record("2026-12-19", 111, "")


def test_corrupt_or_unsupported_state_is_rejected(tmp_path: Path) -> None:
    state_path = tmp_path / DAILY_FILENAME
    state_path.write_text("{bad", encoding="utf-8")
    with pytest.raises(DailyClaimError, match="Could not read"):
        DailyClaims.load(tmp_path)

    state_path.write_text('{"schema_version": 99, "date": "2026-12-19", "claims": {}}', encoding="utf-8")
    with pytest.raises(DailyClaimError, match="unsupported format"):
        DailyClaims.load(tmp_path)

    state_path.write_text('{"schema_version": 1, "date": "bad", "claims": {}}', encoding="utf-8")
    with pytest.raises(DailyClaimError, match="invalid date"):
        DailyClaims.load(tmp_path)

    state_path.write_text(
        '{"schema_version": 1, "date": "2026-12-19", "claims": {"111": 5}}',
        encoding="utf-8",
    )
    with pytest.raises(DailyClaimError, match="invalid claims"):
        DailyClaims.load(tmp_path)


def test_save_leaves_no_temporary_files_and_uses_private_mode(tmp_path: Path) -> None:
    claims = DailyClaims.load(tmp_path)
    claims.record("2026-12-19", 111, "alpha")
    assert not list(tmp_path.glob("*.tmp"))
    assert (tmp_path / DAILY_FILENAME).stat().st_mode & 0o777 == 0o600
