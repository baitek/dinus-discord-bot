from __future__ import annotations

import pytest

from dinus_bot.dinosaurs.catalog_import import SOURCE_URL, merge_catalog, parse_source, slugify

SAMPLE_SOURCE = """\ufeffA to Z Dinosaurs

A
Alpha - First fact about Alpha.
Amurosaurus  - Double space before the dash.

Cryolophosaurus -This crested dinosaur was once known as "Elvisaurus."

E to H Dinosaurs
You will find many "firsts" in this collection of dinosaurs.

Daemonosauru 0s This "evil lizard" was a close relative of Coelophysis.
Kukufeldia Yet another ornithopod that was once lumped in with Iguanodon.
Limaysaurus  It was once classified as a species of Rebbachisaurus.
Linhevenato -r This troodont was recently discovered in Mongolia.
Talenkauen A rare ornithopod from South America.
Tianyulong  -Why did this ornithopod have feathers?

Beta – En dash fact.
Gamma — Em dash fact.
Tyrannosaurus Rex - King.
"""


def test_parse_source_handles_headings_paragraphs_and_malformed_lines() -> None:
    entries = parse_source(SAMPLE_SOURCE)
    by_id = {entry.id: entry for entry in entries}

    assert len(entries) == 12
    assert by_id["alpha"].source_fact == "First fact about Alpha."
    assert by_id["amurosaurus"].source_fact == "Double space before the dash."
    assert by_id["cryolophosaurus"].source_name == "Cryolophosaurus"
    assert by_id["cryolophosaurus"].source_fact.startswith("This crested dinosaur")
    assert by_id["daemonosaurus"].source_name == "Daemonosaurus"
    assert by_id["daemonosaurus"].source_fact.startswith('This "evil lizard"')
    assert by_id["kukufeldia"].source_fact == (
        "Yet another ornithopod that was once lumped in with Iguanodon."
    )
    assert by_id["limaysaurus"].source_fact.startswith("It was once classified")
    assert by_id["linhevenator"].source_name == "Linhevenator"
    assert by_id["linhevenator"].source_fact == "This troodont was recently discovered in Mongolia."
    assert by_id["talenkauen"].source_fact == "A rare ornithopod from South America."
    assert by_id["tianyulong"].source_name == "Tianyulong"
    assert by_id["tianyulong"].source_fact == "Why did this ornithopod have feathers?"
    assert by_id["beta"].source_fact == "En dash fact."
    assert by_id["gamma"].source_fact == "Em dash fact."
    assert by_id["tyrannosaurus-rex"].source_name == "Tyrannosaurus Rex"


def test_parse_source_rejects_duplicate_ids() -> None:
    with pytest.raises(ValueError, match="Duplicate source entry"):
        parse_source("Alpha - One.\nAlpha - Two.\n")


def test_parse_source_rejects_empty_input() -> None:
    with pytest.raises(ValueError, match="No dinosaur entries"):
        parse_source("A to Z Dinosaurs\nLetter only\n")


def test_slugify() -> None:
    assert slugify("Tyrannosaurus Rex") == "tyrannosaurus-rex"
    assert slugify("Amurosaurus  - something") == "amurosaurus-something"
    assert slugify("Dinuś") == "dinus"
    with pytest.raises(ValueError, match="Cannot create an id"):
        slugify("---")


def test_merge_catalog_adds_drafts_and_preserves_existing_content() -> None:
    parsed = parse_source("Alpha - Source A.\nBeta - Source B.\n")
    existing = {
        "schema_version": 1,
        "source_url": SOURCE_URL,
        "entries": [
            {
                "id": "alpha",
                "source_name": "Alpha",
                "status": "ready",
                "display_name": "Alfa",
                "fact_pl": "Polski fakt.",
                "image": {
                    "file": "assets/dinosaurs/alpha.jpg",
                    "author": "Author",
                    "license": "CC0",
                    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Alpha.jpg",
                },
                "excluded_reason": None,
            }
        ],
    }

    merged, summary = merge_catalog(existing, parsed)

    assert summary.parsed == 2
    assert summary.added == 1
    assert summary.preserved == 1
    assert len(merged["entries"]) == 2
    assert merged["entries"][0]["status"] == "ready"
    assert merged["entries"][0]["display_name"] == "Alfa"
    assert merged["entries"][1] == {
        "id": "beta",
        "source_name": "Beta",
        "status": "draft",
        "display_name": None,
        "fact_pl": None,
        "basic_data": None,
        "image": None,
        "excluded_reason": None,
    }


def test_merge_catalog_from_scratch_and_collision() -> None:
    parsed = parse_source("Alpha - Fact.")
    merged, summary = merge_catalog(None, parsed)
    assert summary.added == 1
    assert merged["schema_version"] == 1
    assert merged["source_url"] == SOURCE_URL

    collision = {
        "schema_version": 1,
        "source_url": SOURCE_URL,
        "entries": [{"id": "alpha", "source_name": "Different", "status": "draft"}],
    }
    with pytest.raises(ValueError, match="id collision"):
        merge_catalog(collision, parsed)
