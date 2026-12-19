from __future__ import annotations

from pathlib import Path

import pytest

from dinus_bot.content import BasicData, Fact, ImageCredit
from dinus_bot.embeds import BASIC_DATA_FIELD_NAME, EMBED_COLOR, FOOTER_TEXT, build_fact_embed


def make_fact(
    image_file: str = "assets/dinosaurs/test.jpg",
    basic_data: BasicData | None = None,
) -> Fact:
    return Fact(
        id="testosaurus",
        source_name="Testosaurus",
        display_name="Testozaur",
        fact_pl="To jest polski fakt o testozaurze.",
        basic_data=basic_data
        or BasicData(
            time="150-145 mln lat temu",
            length="9 m",
            height="4 m",
            weight="2 t",
            diet="rośliny",
        ),
        image=ImageCredit(
            file=image_file,
            author="Jan Artysta",
            license="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0",
            source_url="https://commons.wikimedia.org/wiki/File:Testosaurus.jpg",
        ),
    )


def test_build_fact_embed_matches_content_and_credit(tmp_path: Path) -> None:
    image_path = tmp_path / "assets/dinosaurs/test.jpg"
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"fake image bytes")

    embed, file = build_fact_embed(make_fact(), tmp_path)

    assert embed.title == "Testozaur"
    assert embed.url == "https://commons.wikimedia.org/wiki/File:Testosaurus.jpg"
    assert embed.description == "To jest polski fakt o testozaurze."
    assert embed.color.value == EMBED_COLOR
    field = embed.fields[0]
    assert field.name == BASIC_DATA_FIELD_NAME
    assert field.value == (
        "Czas: 150-145 mln lat temu\nDługość: 9 m\nWysokość: 4 m\nWaga: 2 t\nPokarm: rośliny"
    )
    assert field.inline is False
    assert embed.author.name == "Ilustracja: Jan Artysta · CC BY-SA 4.0"
    assert embed.author.url == "https://creativecommons.org/licenses/by-sa/4.0"
    assert embed.image.url == "attachment://testosaurus.jpg"
    assert embed.footer.text == FOOTER_TEXT
    assert file.filename == "testosaurus.jpg"


def test_missing_image_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not found"):
        build_fact_embed(make_fact(), tmp_path)


def test_build_fact_embed_omits_missing_height(tmp_path: Path) -> None:
    image_path = tmp_path / "assets/dinosaurs/test.jpg"
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"fake image bytes")
    basic_data = BasicData(
        time="69-66 mln lat temu",
        length="12 m",
        height=None,
        weight="7 t",
        diet="mięso",
    )

    embed, _ = build_fact_embed(make_fact(basic_data=basic_data), tmp_path)

    assert embed.fields[0].value == ("Czas: 69-66 mln lat temu\nDługość: 12 m\nWaga: 7 t\nPokarm: mięso")
