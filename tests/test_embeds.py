from __future__ import annotations

from pathlib import Path

import pytest

from dinus_bot.content import Fact, ImageCredit
from dinus_bot.embeds import EMBED_COLOR, FOOTER_TEXT, build_fact_embed


def make_fact(image_file: str = "assets/dinosaurs/test.jpg") -> Fact:
    return Fact(
        id="testosaurus",
        source_name="Testosaurus",
        display_name="Testozaur",
        fact_pl="To jest polski fakt o testozaurze.",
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
    assert embed.author.name == "Ilustracja: Jan Artysta · CC BY-SA 4.0"
    assert embed.author.url == "https://creativecommons.org/licenses/by-sa/4.0"
    assert embed.image.url == "attachment://testosaurus.jpg"
    assert embed.footer.text == FOOTER_TEXT
    assert file.filename == "testosaurus.jpg"


def test_missing_image_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not found"):
        build_fact_embed(make_fact(), tmp_path)
