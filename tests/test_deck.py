from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from dinus_bot.dinosaurs.deck import DECK_FILENAME, DeckError, FactDeck


def test_draw_cycles_through_every_available_id_once(tmp_path: Path) -> None:
    deck = FactDeck.load(tmp_path, rng=random.Random(7))
    ids = ["alpha", "beta", "gamma", "delta"]

    first_cycle = [deck.draw(ids) for _ in ids]
    assert sorted(first_cycle) == sorted(ids)
    assert len(set(first_cycle)) == len(ids)

    second_cycle = [deck.draw(ids) for _ in ids]
    assert sorted(second_cycle) == sorted(ids)
    assert len(set(second_cycle)) == len(ids)


def test_state_persists_across_restarts(tmp_path: Path) -> None:
    ids = ["alpha", "beta", "gamma"]
    deck = FactDeck.load(tmp_path, rng=random.Random(1))
    first = deck.draw(ids)
    remaining_before = list(deck.remaining)

    reloaded = FactDeck.load(tmp_path, rng=random.Random(99))
    assert reloaded.remaining == remaining_before
    state = json.loads((tmp_path / DECK_FILENAME).read_text(encoding="utf-8"))
    assert state == {"schema_version": 1, "remaining": remaining_before}

    rest = [reloaded.draw(ids) for _ in range(len(ids) - 1)]
    assert len(set([first, *rest])) == len(ids)


def test_removed_content_ids_are_pruned(tmp_path: Path) -> None:
    deck = FactDeck.load(tmp_path, rng=random.Random(3))
    deck.remaining = ["gone", "beta", "gone", "alpha"]

    first = deck.draw(["alpha", "beta", "gamma"])
    assert first in {"alpha", "beta"}
    assert "gone" not in deck.remaining
    assert "gone" not in (tmp_path / DECK_FILENAME).read_text(encoding="utf-8")

    second = deck.draw(["alpha", "beta", "gamma"])
    assert {first, second} == {"alpha", "beta"}
    assert deck.remaining == []

    third = deck.draw(["alpha", "beta", "gamma"])
    assert third in {"alpha", "beta", "gamma"}


def test_empty_available_set_raises(tmp_path: Path) -> None:
    deck = FactDeck.load(tmp_path)
    with pytest.raises(DeckError, match="no ready facts"):
        deck.draw([])


def test_corrupt_or_unsupported_state_is_rejected(tmp_path: Path) -> None:
    state_path = tmp_path / DECK_FILENAME
    state_path.write_text("{bad", encoding="utf-8")
    with pytest.raises(DeckError, match="Could not read"):
        FactDeck.load(tmp_path)

    state_path.write_text('{"schema_version": 99, "remaining": []}', encoding="utf-8")
    with pytest.raises(DeckError, match="unsupported format"):
        FactDeck.load(tmp_path)

    state_path.write_text('{"schema_version": 1, "remaining": [1, 2]}', encoding="utf-8")
    with pytest.raises(DeckError, match="invalid remaining"):
        FactDeck.load(tmp_path)


def test_draw_leaves_no_temporary_files(tmp_path: Path) -> None:
    deck = FactDeck.load(tmp_path, rng=random.Random(0))
    deck.draw(["alpha"])
    assert not list(tmp_path.glob("*.tmp"))
    assert (tmp_path / DECK_FILENAME).stat().st_mode & 0o777 == 0o600
