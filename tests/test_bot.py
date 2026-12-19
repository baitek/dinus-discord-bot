from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import discord

from dinus_bot.bot import COMMAND_NAME, DinusBot
from dinus_bot.config import Settings
from dinus_bot.content import BasicData, Catalog, CatalogEntry, ImageCredit
from dinus_bot.deck import DECK_FILENAME, FactDeck

GUILD_ID = 111111111111111111
CHANNEL_ID = 222222222222222222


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
    ) -> None:
        self._done = True
        self.sent.append({"content": content, "embed": embed, "file": file, "ephemeral": ephemeral})

    def is_done(self) -> bool:
        return self._done


def make_interaction(guild_id: int = GUILD_ID, channel_id: int = CHANNEL_ID) -> Any:
    response = FakeResponse()
    interaction = SimpleNamespace(
        id=123,
        guild_id=guild_id,
        channel_id=channel_id,
        response=response,
    )
    return interaction


def make_bot(tmp_path: Path) -> DinusBot:
    image_path = tmp_path / "assets/dinosaurs/testosaurus.jpg"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(b"fake image")
    catalog = Catalog(
        source_url="https://example.com/source.txt",
        entries=(
            CatalogEntry(
                id="testosaurus",
                source_name="Testosaurus",
                status="ready",
                display_name="Testozaur",
                fact_pl="Testowy fakt o testozaurze.",
                basic_data=BasicData(
                    time="150-145 mln lat temu",
                    length="9 m",
                    height="4 m",
                    weight="2 t",
                    diet="rośliny",
                ),
                image=ImageCredit(
                    file="assets/dinosaurs/testosaurus.jpg",
                    author="Jan Artysta",
                    license="CC BY 4.0",
                    license_url="https://creativecommons.org/licenses/by/4.0",
                    source_url="https://commons.wikimedia.org/wiki/File:Testosaurus.jpg",
                ),
            ),
        ),
    )
    settings = Settings(
        token="token",
        guild_id=GUILD_ID,
        channel_id=CHANNEL_ID,
        state_dir=tmp_path / "state",
        log_level="INFO",
    )
    deck = FactDeck.load(settings.state_dir)
    return DinusBot(
        settings=settings,
        catalog=catalog,
        content_root=tmp_path,
        deck=deck,
    )


def test_command_is_registered_as_guild_command(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    guild = discord.Object(id=GUILD_ID)
    command = bot.tree.get_command(COMMAND_NAME, guild=guild)
    assert command is not None
    assert command.name == "dinuś"
    assert bot.tree.get_command(COMMAND_NAME) is None


def test_command_posts_public_embed_and_attachment(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction()

    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is False
    assert message["content"] is None
    assert message["embed"].title == "Testozaur"
    assert message["embed"].description == "Testowy fakt o testozaurze."
    assert message["embed"].fields[0].name == "Podstawowe dane"
    assert "Czas: 150-145 mln lat temu" in message["embed"].fields[0].value
    assert message["file"].filename == "testosaurus.jpg"
    state = (tmp_path / "state" / DECK_FILENAME).read_text(encoding="utf-8")
    assert '"remaining": []' in state


def test_command_rejects_other_channel_without_drawing(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction(channel_id=999)

    asyncio.run(bot.handle_command(interaction))

    assert len(interaction.response.sent) == 1
    message = interaction.response.sent[0]
    assert message["ephemeral"] is True
    assert message["embed"] is None
    assert str(CHANNEL_ID) in message["content"]
    assert not (tmp_path / "state" / DECK_FILENAME).exists()


def test_command_rejects_other_guild_without_drawing(tmp_path: Path) -> None:
    bot = make_bot(tmp_path)
    interaction = make_interaction(guild_id=999)

    asyncio.run(bot.handle_command(interaction))

    assert interaction.response.sent[0]["ephemeral"] is True
    assert not (tmp_path / "state" / DECK_FILENAME).exists()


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
