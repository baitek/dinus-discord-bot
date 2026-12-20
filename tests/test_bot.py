from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import discord

from dinus_bot.dinosaurs.bot import COMMAND_NAME, REJECTION_DELETE_AFTER, DinusBot
from dinus_bot.dinosaurs.config import Settings
from dinus_bot.dinosaurs.content import BasicData, Catalog, CatalogEntry, ImageCredit
from dinus_bot.dinosaurs.daily import DAILY_FILENAME, DailyClaims
from dinus_bot.dinosaurs.deck import DECK_FILENAME, FactDeck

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
        file: discord.File | None = None,
        ephemeral: bool = False,
        delete_after: float | None = None,
    ) -> None:
        self._done = True
        self.sent.append(
            {
                "content": content,
                "embed": embed,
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
    interaction = SimpleNamespace(
        id=123,
        guild_id=guild_id,
        channel_id=channel_id,
        user=SimpleNamespace(id=user_id),
        response=response,
    )
    return interaction


def make_catalog(
    tmp_path: Path,
    fact_ids: tuple[str, ...] = ("testosaurus",),
) -> Catalog:
    entries = []
    for index, fact_id in enumerate(fact_ids, start=1):
        image_path = tmp_path / f"assets/dinosaurs/{fact_id}.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(b"fake image")
        display_name = "Testozaur" if index == 1 else f"Testozaur {index}"
        entries.append(
            CatalogEntry(
                id=fact_id,
                source_name=display_name,
                status="ready",
                display_name=display_name,
                fact_pl=f"{display_name} był testowym dinozaurem.",
                basic_data=BasicData(
                    time="150-145 mln lat temu",
                    length="9 m",
                    height="4 m",
                    weight="2 t",
                    diet="rośliny",
                ),
                image=ImageCredit(
                    file=f"assets/dinosaurs/{fact_id}.jpg",
                    author="Jan Artysta",
                    license="CC BY 4.0",
                    license_url="https://creativecommons.org/licenses/by/4.0",
                    source_url=f"https://commons.wikimedia.org/wiki/File:{fact_id}.jpg",
                ),
            )
        )
    return Catalog(
        source_url="https://example.com/source.txt",
        entries=tuple(entries),
    )


def make_bot(
    tmp_path: Path,
    *,
    now: Any = None,
    daily_limit: int = 1,
    fact_ids: tuple[str, ...] = ("testosaurus",),
) -> DinusBot:
    catalog = make_catalog(tmp_path, fact_ids)
    settings = Settings(
        token="token",
        guild_id=GUILD_ID,
        channel_id=CHANNEL_ID,
        state_dir=tmp_path / "state",
        log_level="INFO",
        daily_limit=daily_limit,
    )
    deck = FactDeck.load(settings.state_dir)
    daily_claims = DailyClaims.load(settings.state_dir)
    return DinusBot(
        settings=settings,
        catalog=catalog,
        content_root=tmp_path,
        deck=deck,
        daily_claims=daily_claims,
        now=now,
    )


def test_command_is_registered_as_guild_command(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    guild = discord.Object(id=GUILD_ID)
    command = bot.tree.get_command(COMMAND_NAME, guild=guild)
    assert command is not None
    assert command.name == "dinuś"
    assert bot.tree.get_command(COMMAND_NAME) is None
    assert bot.tree.get_command("dzisiaj", guild=guild) is None


def test_command_posts_public_embed_and_attachment(tmp_path: Path) -> None:
    bot = make_bot(
        tmp_path,
        now=lambda: datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW),
    )
    interaction = make_interaction()

    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is False
    assert message["content"] is None
    assert message["embed"].title == "Dzisiaj jesteś **Testozaurem**!!"
    assert message["embed"].description == "**Testozaur** był testowym dinozaurem."
    assert message["embed"].fields[0].name == "Podstawowe dane"
    assert "Czas: 150-145 mln lat temu" in message["embed"].fields[0].value
    assert message["file"].filename == "testosaurus.jpg"
    deck_state = (tmp_path / "state" / DECK_FILENAME).read_text(encoding="utf-8")
    assert '"remaining": []' in deck_state
    daily_state = json.loads((tmp_path / "state" / DAILY_FILENAME).read_text(encoding="utf-8"))
    assert daily_state == {
        "schema_version": 2,
        "date": "2026-12-19",
        "claims": {str(USER_ID): ["testosaurus"]},
    }


def test_command_rejects_other_channel_without_drawing(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction(channel_id=999)

    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is True
    assert message["embed"] is None
    assert str(CHANNEL_ID) in message["content"]
    assert message["delete_after"] == REJECTION_DELETE_AFTER
    assert not (tmp_path / "state" / DECK_FILENAME).exists()
    assert not (tmp_path / "state" / DAILY_FILENAME).exists()


def test_command_rejects_other_guild_without_drawing(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction(guild_id=999)

    asyncio.run(bot.handle_command(interaction))

    assert interaction.response.sent[0]["ephemeral"] is True
    assert interaction.response.sent[0]["delete_after"] == REJECTION_DELETE_AFTER
    assert not (tmp_path / "state" / DECK_FILENAME).exists()
    assert not (tmp_path / "state" / DAILY_FILENAME).exists()


def test_command_allows_each_user_once_per_date(tmp_path: Path) -> None:
    bot = make_bot(
        tmp_path,
        now=lambda: datetime(2026, 12, 19, 23, 59, tzinfo=WARSAW),
    )
    first = make_interaction()
    repeat = make_interaction()
    other_user = make_interaction(user_id=USER_ID + 1)

    asyncio.run(bot.handle_command(first))
    asyncio.run(bot.handle_command(repeat))
    asyncio.run(bot.handle_command(other_user))

    assert first.response.sent[0]["ephemeral"] is False
    assert repeat.response.sent[0]["ephemeral"] is True
    assert other_user.response.sent[0]["ephemeral"] is False
    assert repeat.response.sent[0]["content"] == "Dzisiaj jesteś **Testozaurem**!!"
    daily_state = json.loads((tmp_path / "state" / DAILY_FILENAME).read_text(encoding="utf-8"))
    assert set(daily_state["claims"]) == {str(USER_ID), str(USER_ID + 1)}


def test_command_allows_configured_daily_limit_per_user(tmp_path: Path) -> None:
    bot = make_bot(
        tmp_path,
        daily_limit=2,
        fact_ids=("testosaurus", "secondosaurus"),
        now=lambda: datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW),
    )
    first = make_interaction()
    second = make_interaction()
    over_limit = make_interaction()
    other_user = make_interaction(user_id=USER_ID + 1)

    for interaction in (first, second, over_limit, other_user):
        asyncio.run(bot.handle_command(interaction))

    assert first.response.sent[0]["ephemeral"] is False
    assert second.response.sent[0]["ephemeral"] is False
    assert over_limit.response.sent[0]["ephemeral"] is True
    assert other_user.response.sent[0]["ephemeral"] is False
    first_embed = first.response.sent[0]["embed"]
    second_embed = second.response.sent[0]["embed"]
    assert first_embed.description != second_embed.description
    limit_message = over_limit.response.sent[0]["content"]
    assert "Wykorzystano dzienny limit" in limit_message
    assert "**Testozaurem**" in limit_message
    assert "**Testozaur 2em**" in limit_message

    daily_state = json.loads((tmp_path / "state" / DAILY_FILENAME).read_text(encoding="utf-8"))
    user_claims = daily_state["claims"][str(USER_ID)]
    assert len(user_claims) == 2
    assert set(user_claims) == {"testosaurus", "secondosaurus"}
    assert len(daily_state["claims"][str(USER_ID + 1)]) == 1


def test_command_resets_at_local_midnight_not_after_24_hours(tmp_path: Path) -> None:
    current = [datetime(2026, 12, 19, 23, 59, tzinfo=WARSAW)]
    bot = make_bot(tmp_path, now=lambda: current[0])

    first = make_interaction()
    asyncio.run(bot.handle_command(first))

    current[0] = datetime(2026, 12, 20, 0, 1, tzinfo=WARSAW)
    next_day = make_interaction()
    asyncio.run(bot.handle_command(next_day))

    assert first.response.sent[0]["ephemeral"] is False
    assert next_day.response.sent[0]["ephemeral"] is False
    daily_state = json.loads((tmp_path / "state" / DAILY_FILENAME).read_text(encoding="utf-8"))
    assert daily_state["date"] == "2026-12-20"
    assert daily_state["claims"] == {str(USER_ID): ["testosaurus"]}


def test_command_claim_persists_across_restart(tmp_path: Path) -> None:
    def fixed_now() -> datetime:
        return datetime(2026, 12, 19, 12, 0, tzinfo=WARSAW)

    first_bot = make_bot(tmp_path, now=fixed_now)
    first = make_interaction()
    asyncio.run(first_bot.handle_command(first))

    second_bot = make_bot(tmp_path, now=fixed_now)
    repeat = make_interaction()
    asyncio.run(second_bot.handle_command(repeat))

    assert first.response.sent[0]["ephemeral"] is False
    assert repeat.response.sent[0]["ephemeral"] is True


def test_draw_error_reports_ephemeral_failure(tmp_path: Path, monkeypatch: Any) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction()

    def broken_draw(_: Any) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(FactDeck, "draw", broken_draw)
    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    assert interaction.response.sent[0]["ephemeral"] is True
    assert "Nie udało się" in interaction.response.sent[0]["content"]
    assert not (tmp_path / "state" / DAILY_FILENAME).exists()


def test_missing_image_reports_ephemeral_failure(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    (tmp_path / "assets/dinosaurs/testosaurus.jpg").unlink()
    interaction = make_interaction()

    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is True
    assert message["embed"] is None
    assert "Nie udało się" in message["content"]
    assert not (tmp_path / "state" / DAILY_FILENAME).exists()
