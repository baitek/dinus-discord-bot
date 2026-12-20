from __future__ import annotations

from pathlib import Path
from typing import Any

import discord

from dinus_bot.__main__ import main
from dinus_bot.dinosaurs.bot import COMMAND_NAME, DinusBot

REPO_ROOT = Path(__file__).resolve().parents[1]
GUILD_ID = "111111111111111111"
DINO_CHANNEL_ID = "222222222222222222"
SKIN_CHANNEL_ID = "333333333333333333"


def set_valid_env(monkeypatch: Any, tmp_path: Path) -> None:
    values = {
        "DISCORD_BOT_TOKEN": "token",
        "DISCORD_GUILD_ID": GUILD_ID,
        "DISCORD_DINUS_CHANNEL_ID": DINO_CHANNEL_ID,
        "DISCORD_SKIN_CHANNEL_ID": SKIN_CHANNEL_ID,
        "DINUS_STATE_DIR": str(tmp_path / "state"),
        "DINUS_CONTENT_ROOT": str(REPO_ROOT),
        "DINUS_TIMEZONE": "Europe/Warsaw",
        "DINUS_LOG_LEVEL": "CRITICAL",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_main_registers_both_commands(monkeypatch: Any, tmp_path: Path) -> None:
    set_valid_env(monkeypatch, tmp_path)
    monkeypatch.setenv("DINUS_DAILY_LIMIT", "4")
    registered: list[str] = []
    limits: list[int] = []

    def fake_run(self: DinusBot, *args: Any, **kwargs: Any) -> None:
        guild = discord.Object(id=int(GUILD_ID))
        registered.extend(command.name for command in self.tree.get_commands(guild=guild))
        limits.append(self.settings.daily_limit)

    monkeypatch.setattr(DinusBot, "run", fake_run)

    assert main() == 0
    assert set(registered) == {COMMAND_NAME, "gun"}
    assert limits == [4]


def test_main_rejects_invalid_daily_limit(monkeypatch: Any, tmp_path: Path, capsys: Any) -> None:
    set_valid_env(monkeypatch, tmp_path)
    monkeypatch.setenv("DINUS_DAILY_LIMIT", "0")

    assert main() == 2
    assert "DINUS_DAILY_LIMIT must be a positive integer" in capsys.readouterr().err


def test_main_rejects_missing_skin_channel(monkeypatch: Any, tmp_path: Path, capsys: Any) -> None:
    set_valid_env(monkeypatch, tmp_path)
    monkeypatch.delenv("DISCORD_SKIN_CHANNEL_ID")

    assert main() == 2
    assert "DISCORD_SKIN_CHANNEL_ID must be a positive numeric Discord ID" in capsys.readouterr().err


def test_main_rejects_same_dinosaur_and_skin_channel(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
) -> None:
    set_valid_env(monkeypatch, tmp_path)
    monkeypatch.setenv("DISCORD_SKIN_CHANNEL_ID", DINO_CHANNEL_ID)

    assert main() == 2
    assert "must differ from DISCORD_DINUS_CHANNEL_ID" in capsys.readouterr().err
