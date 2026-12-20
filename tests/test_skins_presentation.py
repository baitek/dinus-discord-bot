from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from dinus_bot.skins.catalog import Skin, SkinImage
from dinus_bot.skins.presentation import (
    SKIN_EMBED_COLOR,
    build_skin_embed,
    format_release_date,
    format_skin_identity,
)


def make_skin(
    release_date: date | None = date(2024, 3, 5),
    edition: str | None = "Exclusive",
    display_name: str = "Primordium Vandal",
) -> Skin:
    return Skin(
        id="primordium-vandal",
        display_name=display_name,
        release_date=release_date,
        edition=edition,
        image=SkinImage(
            file="assets/skins/primordium-vandal.png",
            source_url="https://media.valorant-api.com/primordium-vandal.png",
        ),
    )


def write_image(root: Path) -> None:
    image_path = root / "assets/skins/primordium-vandal.png"
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"fake image bytes")


def test_format_release_date_uses_polish_dates() -> None:
    assert format_release_date(date(2024, 3, 5)) == "5 marca 2024"
    assert format_release_date(date(2020, 11, 2)) == "2 listopada 2020"
    assert format_release_date(None) == "brak danych"


@pytest.mark.parametrize(
    "month,expected",
    list(
        enumerate(
            [
                "stycznia",
                "lutego",
                "marca",
                "kwietnia",
                "maja",
                "czerwca",
                "lipca",
                "sierpnia",
                "września",
                "października",
                "listopada",
                "grudnia",
            ],
            start=1,
        )
    ),
)
def test_all_polish_month_names(month: int, expected: str) -> None:
    assert format_release_date(date(2024, month, 7)) == f"7 {expected} 2024"


def test_format_skin_identity_uses_capitalized_polish_instrumental_weapon_name() -> None:
    skin = make_skin(display_name="Prelude to Chaos Vandal")
    assert format_skin_identity(skin) == "Dzisiaj jesteś **Vandalem Prelude to Chaos**!!"


@pytest.mark.parametrize(
    "display_name,expected",
    [
        ("Prime Vandal", "Dzisiaj jesteś **Vandalem Prime**!!"),
        ("Oni Phantom", "Dzisiaj jesteś **Phantomem Oni**!!"),
        ("Neo Frontier Sheriff", "Dzisiaj jesteś **Sheriffem Neo Frontier**!!"),
        ("Test Stinger", "Dzisiaj jesteś **Stingerem Test**!!"),
        ("Test Spectre", "Dzisiaj jesteś **Spectrą Test**!!"),
        ("Test Bucky", "Dzisiaj jesteś **Buckym Test**!!"),
        ("Prime Warden", "Dzisiaj jesteś **Wardenem Prime**!!"),
    ],
)
def test_format_skin_identity_hardcodes_weapon_declensions(display_name: str, expected: str) -> None:
    assert format_skin_identity(make_skin(display_name=display_name)) == expected


def test_format_skin_identity_rejects_unknown_weapon() -> None:
    with pytest.raises(ValueError, match="Unsupported weapon name"):
        format_skin_identity(make_skin(display_name="Test Spoon"))


def test_build_skin_embed_is_link_free_and_places_date_below_image(tmp_path: Path) -> None:
    write_image(tmp_path)

    embed, file = build_skin_embed(make_skin(), tmp_path)

    assert embed.description == "Dzisiaj jesteś **Vandalem Primordium**!!"
    assert embed.title is None
    assert embed.url is None
    assert embed.fields == []
    assert embed.color is not None
    assert embed.color.value == SKIN_EMBED_COLOR
    assert embed.image.url == "attachment://primordium-vandal.png"
    assert embed.author.name is None
    assert embed.footer.text == "𝗗𝗮𝘁𝗮 𝘄𝘆𝗱𝗮𝗻𝗶𝗮: 5 marca 2024"
    assert file.filename == "primordium-vandal.png"


def test_build_skin_embed_shows_missing_date_as_brak_danych(tmp_path: Path) -> None:
    write_image(tmp_path)

    embed, _ = build_skin_embed(make_skin(release_date=None, edition=None), tmp_path)

    assert embed.footer.text == "𝗗𝗮𝘁𝗮 𝘄𝘆𝗱𝗮𝗻𝗶𝗮: brak danych"


def test_missing_skin_image_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not found"):
        build_skin_embed(make_skin(), tmp_path)
