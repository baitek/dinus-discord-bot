from __future__ import annotations

import asyncio
import json
import random
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import discord
from discord import app_commands

from dinus_bot.skins.catalog import Skin, SkinCatalog, SkinImage
from dinus_bot.skins.config import SkinSettings
from dinus_bot.skins.feature import REJECTION_DELETE_AFTER, SKIN_COMMAND_NAME, SkinFeature
from dinus_bot.skins.presentation import format_skin_assignment
from dinus_bot.skins.state import (
    SKIN_DAILY_FILENAME,
    SKIN_DECK_FILENAME,
    SkinClaims,
    SkinDeck,
)

GUILD_ID = 111111111111111111
CHANNEL_ID = 222222222222222222
USER_ID = 333333333333333333
WARSAW = ZoneInfo("Europe/Warsaw")


class FakeResponse:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self._done = False

    async def send_message(
        self,
        content: str | None = None,
        *,
        embed: discord.Embed | None = None,
        embeds: Sequence[discord.Embed] | None = None,
        file: discord.File | None = None,
        ephemeral: bool = False,
        delete_after: float | None = None,
    ) -> None:
        self._done = True
        resolved_embeds = list(embeds) if embeds is not None else []
        if embed is not None:
            resolved_embeds.append(embed)
        self.sent.append(
            {
                "content": content,
                "embed": embed,
                "embeds": resolved_embeds,
                "file": file,
                "ephemeral": ephemeral,
                "delete_after": delete_after,
            }
        )

    def is_done(self) -> bool:
        return self._done


def make_interaction(
    guild_id: int = GUILD_ID,
    channel_id: int = CHANNEL_ID,
    user_id: int = USER_ID,
) -> Any:
    response = FakeResponse()
    return SimpleNamespace(
        id=123,
        guild_id=guild_id,
        channel_id=channel_id,
        user=SimpleNamespace(id=user_id),
        response=response,
    )


def make_skin(
    skin_id: str = "primordium-vandal",
    display_name: str = "Primordium Vandal",
    release_date: date | None = date(2024, 3, 5),
    edition: str | None = "Exclusive",
) -> Skin:
    return Skin(
        id=skin_id,
        display_name=display_name,
        release_date=release_date,
        edition=edition,
        image=SkinImage(
            file=f"assets/skins/{skin_id}.png",
            source_url=f"https://media.valorant-api.com/{skin_id}.png",
        ),
    )


def make_catalog(tmp_path: Path, skins: tuple[Skin, ...] | None = None) -> SkinCatalog:
    entries = skins or (make_skin(),)
    for skin in entries:
        image_path = tmp_path / skin.image.file
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(b"fake image")
    return SkinCatalog(
        release_dates_source_url="https://example.com/skins",
        entries=entries,
    )


def make_settings(tmp_path: Path, *, daily_limit: int = 1) -> SkinSettings:
    return SkinSettings(
        guild_id=GUILD_ID,
        channel_id=CHANNEL_ID,
        state_dir=tmp_path / "state",
        timezone="Europe/Warsaw",
        daily_limit=daily_limit,
    )


def make_feature(
    tmp_path: Path,
    *,
    catalog: SkinCatalog | None = None,
    now: Any = None,
    daily_limit: int = 1,
) -> SkinFeature:
    settings = make_settings(tmp_path, daily_limit=daily_limit)
    return SkinFeature(
        settings=settings,
        catalog=catalog or make_catalog(tmp_path),
        content_root=tmp_path,
        deck=SkinDeck.load(settings.state_dir, rng=random.Random(1)),
        daily_claims=SkinClaims.load(settings.state_dir),
        now=now,
    )


def test_command_is_registered_as_guild_command(tmp_path: Path) -> None:
    feature = make_feature(tmp_path)
    tree = app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    guild = discord.Object(id=GUILD_ID)

    feature.register(tree, guild)

    command = tree.get_command(SKIN_COMMAND_NAME, guild=guild)
    assert command is not None
    assert command.name == "gun"
    assert tree.get_command(SKIN_COMMAND_NAME) is None


def test_command_posts_public_link_free_embeds_and_image(tmp_path: Path) -> None:
    feature = make_feature(
        tmp_path,
        now=lambda: datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW),
    )
    interaction = make_interaction()

    asyncio.run(feature.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is False
    assert message["content"] is None
    assert len(message["embeds"]) == 1
    embed = message["embed"]
    assert embed is message["embeds"][0]
    assert embed.description == "Dzisiaj jesteś **Vandalem Primordium**!!"
    assert embed.title is None
    assert embed.url is None
    assert embed.fields == []
    assert embed.image.url == "attachment://primordium-vandal.png"
    assert embed.footer.text == "𝗗𝗮𝘁𝗮 𝘄𝘆𝗱𝗮𝗻𝗶𝗮: 5 marca 2024"
    assert message["file"].filename == "primordium-vandal.png"

    assert (tmp_path / "state" / SKIN_DECK_FILENAME).is_file()
    assert (tmp_path / "state" / SKIN_DAILY_FILENAME).is_file()
    assert not (tmp_path / "state" / "deck.json").exists()
    assert not (tmp_path / "state" / "daily.json").exists()
    daily_state = json.loads((tmp_path / "state" / SKIN_DAILY_FILENAME).read_text(encoding="utf-8"))
    assert daily_state == {
        "schema_version": 2,
        "date": "2026-12-19",
        "claims": {str(USER_ID): ["primordium-vandal"]},
    }


def test_command_shows_missing_date_as_brak_danych(tmp_path: Path) -> None:
    catalog = make_catalog(
        tmp_path,
        (make_skin(release_date=None, edition=None),),
    )
    feature = make_feature(tmp_path, catalog=catalog)
    interaction = make_interaction()

    asyncio.run(feature.handle_command(interaction))

    embed = interaction.response.sent[0]["embed"]
    assert embed.footer.text == "𝗗𝗮𝘁𝗮 𝘄𝘆𝗱𝗮𝗻𝗶𝗮: brak danych"


def test_command_rejects_other_channel_and_guild_without_drawing(tmp_path: Path) -> None:
    feature = make_feature(tmp_path)
    for interaction in (
        make_interaction(channel_id=999),
        make_interaction(guild_id=999),
    ):
        asyncio.run(feature.handle_command(interaction))

        assert len(interaction.response.sent) == 1
        message = interaction.response.sent[0]
        assert message["ephemeral"] is True
        assert message["embed"] is None
        assert message["embeds"] == []
        assert message["file"] is None
        assert str(CHANNEL_ID) in message["content"]
        assert message["delete_after"] == REJECTION_DELETE_AFTER

    assert not (tmp_path / "state" / SKIN_DECK_FILENAME).exists()
    assert not (tmp_path / "state" / SKIN_DAILY_FILENAME).exists()


def test_command_allows_each_user_once_per_date_and_deck_does_not_repeat(tmp_path: Path) -> None:
    skins = (
        make_skin(),
        make_skin("prime-vandal", "Prime Vandal", date(2020, 6, 2), "Premium"),
    )
    feature = make_feature(
        tmp_path,
        catalog=make_catalog(tmp_path, skins),
        now=lambda: datetime(2026, 12, 19, 23, 59, tzinfo=WARSAW),
    )
    first = make_interaction()
    repeat = make_interaction()
    other_user = make_interaction(user_id=USER_ID + 1)

    asyncio.run(feature.handle_command(first))
    asyncio.run(feature.handle_command(repeat))
    asyncio.run(feature.handle_command(other_user))

    assert first.response.sent[0]["ephemeral"] is False
    assert repeat.response.sent[0]["ephemeral"] is True
    assert other_user.response.sent[0]["ephemeral"] is False
    first_embed = first.response.sent[0]["embed"]
    repeat_message = repeat.response.sent[0]["content"]
    assert repeat_message == first_embed.description
    assert repeat_message == "Dzisiaj jesteś **Vandalem Primordium**!!"
    assert other_user.response.sent[0]["embed"].description != first_embed.description

    daily_state = json.loads((tmp_path / "state" / SKIN_DAILY_FILENAME).read_text(encoding="utf-8"))
    assert set(daily_state["claims"]) == {str(USER_ID), str(USER_ID + 1)}
    user_claim = daily_state["claims"][str(USER_ID)]
    other_claim = daily_state["claims"][str(USER_ID + 1)]
    assert len(user_claim) == 1
    assert len(other_claim) == 1
    assert user_claim != other_claim


def test_command_allows_configured_daily_limit_per_user(tmp_path: Path) -> None:
    skins = (
        make_skin(),
        make_skin("prime-vandal", "Prime Vandal", date(2020, 6, 2), "Premium"),
        make_skin("spectrum-phantom", "Spectrum Phantom", date(2021, 9, 8), "Exclusive"),
    )
    feature = make_feature(
        tmp_path,
        catalog=make_catalog(tmp_path, skins),
        daily_limit=2,
        now=lambda: datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW),
    )
    first = make_interaction()
    second = make_interaction()
    over_limit = make_interaction()
    other_user = make_interaction(user_id=USER_ID + 1)

    for interaction in (first, second, over_limit, other_user):
        asyncio.run(feature.handle_command(interaction))

    assert first.response.sent[0]["ephemeral"] is False
    assert second.response.sent[0]["ephemeral"] is False
    assert over_limit.response.sent[0]["ephemeral"] is True
    assert other_user.response.sent[0]["ephemeral"] is False
    assert over_limit.response.sent[0]["embed"] is None
    first_embed = first.response.sent[0]["embed"]
    second_embed = second.response.sent[0]["embed"]
    assert first_embed.description != second_embed.description

    daily_state = json.loads((tmp_path / "state" / SKIN_DAILY_FILENAME).read_text(encoding="utf-8"))
    user_claims = daily_state["claims"][str(USER_ID)]
    assert len(user_claims) == 2
    assert len(set(user_claims)) == 2
    skins_by_id = {skin.id: skin for skin in skins}
    limit_message = over_limit.response.sent[0]["content"]
    assert "Wykorzystano dzienny limit" in limit_message
    for skin_id in user_claims:
        assert format_skin_assignment(skins_by_id[skin_id]) in limit_message
    assert len(daily_state["claims"][str(USER_ID + 1)]) == 1


def test_command_resets_at_local_midnight_not_after_24_hours(tmp_path: Path) -> None:
    current = [datetime(2026, 12, 19, 23, 59, tzinfo=WARSAW)]
    feature = make_feature(tmp_path, now=lambda: current[0])

    first = make_interaction()
    asyncio.run(feature.handle_command(first))

    current[0] = datetime(2026, 12, 20, 0, 1, tzinfo=WARSAW)
    next_day = make_interaction()
    asyncio.run(feature.handle_command(next_day))

    assert first.response.sent[0]["ephemeral"] is False
    assert next_day.response.sent[0]["ephemeral"] is False
    daily_state = json.loads((tmp_path / "state" / SKIN_DAILY_FILENAME).read_text(encoding="utf-8"))
    assert daily_state["date"] == "2026-12-20"
    assert daily_state["claims"] == {str(USER_ID): ["primordium-vandal"]}


def test_command_claim_persists_across_restart(tmp_path: Path) -> None:
    def fixed_now() -> datetime:
        return datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW)

    first_feature = make_feature(tmp_path, now=fixed_now)
    first = make_interaction()
    asyncio.run(first_feature.handle_command(first))

    second_feature = make_feature(tmp_path, now=fixed_now)
    repeat = make_interaction()
    asyncio.run(second_feature.handle_command(repeat))

    assert first.response.sent[0]["ephemeral"] is False
    assert repeat.response.sent[0]["ephemeral"] is True
    assert repeat.response.sent[0]["content"] == first.response.sent[0]["embed"].description


def test_draw_error_reports_ephemeral_failure(tmp_path: Path, monkeypatch: Any) -> None:
    feature = make_feature(tmp_path)
    interaction = make_interaction()

    def broken_draw(_: SkinDeck) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(SkinDeck, "draw", broken_draw)
    asyncio.run(feature.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    assert interaction.response.sent[0]["ephemeral"] is True
    assert "Nie udało się" in interaction.response.sent[0]["content"]
    assert not (tmp_path / "state" / SKIN_DAILY_FILENAME).exists()


def test_missing_image_reports_ephemeral_failure(tmp_path: Path) -> None:
    feature = make_feature(tmp_path)
    (tmp_path / "assets/skins/primordium-vandal.png").unlink()
    interaction = make_interaction()

    asyncio.run(feature.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is True
    assert message["embed"] is None
    assert message["embeds"] == []
    assert "Nie udało się" in message["content"]
    assert not (tmp_path / "state" / SKIN_DAILY_FILENAME).exists()
