from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from dinus_bot.skins.state import (
    SKIN_DAILY_FILENAME,
    SKIN_DECK_FILENAME,
    SkinClaims,
    SkinDeck,
    SkinStateError,
)


def test_skin_deck_cycles_through_every_available_id_once(tmp_path: Path) -> None:
    deck = SkinDeck.load(tmp_path, rng=random.Random(7))
    ids = ["alpha", "beta", "gamma", "delta"]

    first_cycle = [deck.draw(ids) for _ in ids]
    assert sorted(first_cycle) == sorted(ids)
    assert len(set(first_cycle)) == len(ids)

    second_cycle = [deck.draw(ids) for _ in ids]
    assert sorted(second_cycle) == sorted(ids)
    assert len(set(second_cycle)) == len(ids)


def test_skin_deck_persists_in_separate_file(tmp_path: Path) -> None:
    ids = ["alpha", "beta", "gamma"]
    deck = SkinDeck.load(tmp_path, rng=random.Random(1))
    first = deck.draw(ids)
    remaining_before = list(deck.remaining)

    reloaded = SkinDeck.load(tmp_path, rng=random.Random(99))
    assert reloaded.remaining == remaining_before
    state = json.loads((tmp_path / SKIN_DECK_FILENAME).read_text(encoding="utf-8"))
    assert state == {"schema_version": 1, "remaining": remaining_before}
    assert not (tmp_path / "deck.json").exists()

    rest = [reloaded.draw(ids) for _ in range(len(ids) - 1)]
    assert len(set([first, *rest])) == len(ids)


def test_skin_deck_prunes_removed_ids(tmp_path: Path) -> None:
    deck = SkinDeck.load(tmp_path, rng=random.Random(3))
    deck.remaining = ["gone", "beta", "gone", "alpha"]

    first = deck.draw(["alpha", "beta", "gamma"])
    assert first in {"alpha", "beta"}
    assert "gone" not in deck.remaining
    assert "gone" not in (tmp_path / SKIN_DECK_FILENAME).read_text(encoding="utf-8")


def test_skin_deck_empty_available_set_raises(tmp_path: Path) -> None:
    deck = SkinDeck.load(tmp_path)
    with pytest.raises(SkinStateError, match="no ready skins"):
        deck.draw([])


def test_skin_deck_rejects_corrupt_state(tmp_path: Path) -> None:
    state_path = tmp_path / SKIN_DECK_FILENAME
    state_path.write_text("{bad", encoding="utf-8")
    with pytest.raises(SkinStateError, match="Could not read skin deck state"):
        SkinDeck.load(tmp_path)

    state_path.write_text('{"schema_version": 99, "remaining": []}', encoding="utf-8")
    with pytest.raises(SkinStateError, match="unsupported format"):
        SkinDeck.load(tmp_path)

    state_path.write_text('{"schema_version": 1, "remaining": [1, 2]}', encoding="utf-8")
    with pytest.raises(SkinStateError, match="invalid remaining list"):
        SkinDeck.load(tmp_path)


def test_skin_deck_uses_private_file_mode_without_temp_files(tmp_path: Path) -> None:
    deck = SkinDeck.load(tmp_path, rng=random.Random(0))
    deck.draw(["alpha"])
    assert not list(tmp_path.glob("*.tmp"))
    assert (tmp_path / SKIN_DECK_FILENAME).stat().st_mode & 0o777 == 0o600


def test_skin_claims_record_reload_and_reset_by_date(tmp_path: Path) -> None:
    claims = SkinClaims.load(tmp_path)
    assert claims.claimed_skins("2026-12-19", 111) == ()

    claims.record("2026-12-19", 111, "primordium-vandal")
    assert claims.claimed_skins("2026-12-19", 111) == ("primordium-vandal",)
    assert claims.claimed_skins("2026-12-19", 222) == ()
    assert claims.claimed_skins("2026-12-20", 111) == ()

    reloaded = SkinClaims.load(tmp_path)
    assert reloaded.claimed_skins("2026-12-19", 111) == ("primordium-vandal",)
    state = json.loads((tmp_path / SKIN_DAILY_FILENAME).read_text(encoding="utf-8"))
    assert state == {
        "schema_version": 2,
        "date": "2026-12-19",
        "claims": {"111": ["primordium-vandal"]},
    }
    assert not (tmp_path / "daily.json").exists()

    reloaded.record("2026-12-20", 111, "prime-vandal")
    assert reloaded.claimed_skins("2026-12-19", 111) == ()
    assert reloaded.claimed_skins("2026-12-20", 111) == ("prime-vandal",)


def test_skin_claims_multiple_claims_are_kept_in_order(tmp_path: Path) -> None:
    claims = SkinClaims.load(tmp_path)
    claims.record("2026-12-19", 111, "alpha")
    claims.record("2026-12-19", 111, "beta")

    assert claims.claimed_skins("2026-12-19", 111) == ("alpha", "beta")
    reloaded = SkinClaims.load(tmp_path)
    assert reloaded.claimed_skins("2026-12-19", 111) == ("alpha", "beta")


def test_skin_claims_upgrade_legacy_single_claim_state(tmp_path: Path) -> None:
    state_path = tmp_path / SKIN_DAILY_FILENAME
    state_path.write_text(
        '{"schema_version": 1, "date": "2026-12-19", "claims": {"111": "primordium-vandal"}}',
        encoding="utf-8",
    )

    claims = SkinClaims.load(tmp_path)
    assert claims.claimed_skins("2026-12-19", 111) == ("primordium-vandal",)

    claims.record("2026-12-19", 111, "prime-vandal")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state == {
        "schema_version": 2,
        "date": "2026-12-19",
        "claims": {"111": ["primordium-vandal", "prime-vandal"]},
    }


def test_skin_claims_reject_invalid_values(tmp_path: Path) -> None:
    claims = SkinClaims.load(tmp_path)
    with pytest.raises(SkinStateError, match="Invalid skin claim date"):
        claims.record("19-12-2026", 111, "alpha")
    with pytest.raises(SkinStateError, match="Skin id must not be empty"):
        claims.record("2026-12-19", 222, "")


def test_skin_claims_reject_corrupt_state(tmp_path: Path) -> None:
    state_path = tmp_path / SKIN_DAILY_FILENAME
    state_path.write_text("{bad", encoding="utf-8")
    with pytest.raises(SkinStateError, match="Could not read skin daily state"):
        SkinClaims.load(tmp_path)

    state_path.write_text('{"schema_version": 99, "date": "2026-12-19", "claims": {}}', encoding="utf-8")
    with pytest.raises(SkinStateError, match="unsupported format"):
        SkinClaims.load(tmp_path)

    state_path.write_text('{"schema_version": 2, "date": "bad", "claims": {}}', encoding="utf-8")
    with pytest.raises(SkinStateError, match="invalid date"):
        SkinClaims.load(tmp_path)

    for claims_payload in (
        '{"111": 5}',
        '{"111": []}',
        '{"111": ["valid", 5]}',
        '{"111": [""]}',
        '{"": ["valid"]}',
    ):
        state_path.write_text(
            f'{{"schema_version": 2, "date": "2026-12-19", "claims": {claims_payload}}}',
            encoding="utf-8",
        )
        with pytest.raises(SkinStateError, match="invalid claims map"):
            SkinClaims.load(tmp_path)

    state_path.write_text(
        '{"schema_version": 1, "date": "2026-12-19", "claims": {"111": 5}}',
        encoding="utf-8",
    )
    with pytest.raises(SkinStateError, match="invalid claims map"):
        SkinClaims.load(tmp_path)


def test_skin_claims_use_private_file_mode_without_temp_files(tmp_path: Path) -> None:
    claims = SkinClaims.load(tmp_path)
    claims.record("2026-12-19", 111, "alpha")
    assert not list(tmp_path.glob("*.tmp"))
    assert (tmp_path / SKIN_DAILY_FILENAME).stat().st_mode & 0o777 == 0o600
