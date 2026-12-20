from __future__ import annotations

from pathlib import Path

import pytest

from dinus_bot.skins.config import SkinConfigError, load_skin_settings


def test_load_skin_settings_valid() -> None:
    settings = load_skin_settings(
        guild_id=111,
        state_dir=Path("/tmp/state"),
        timezone="Europe/Warsaw",
        daily_limit=3,
        env={"DISCORD_SKIN_CHANNEL_ID": " 222 "},
    )

    assert settings.guild_id == 111
    assert settings.channel_id == 222
    assert settings.state_dir == Path("/tmp/state")
    assert settings.timezone == "Europe/Warsaw"
    assert settings.daily_limit == 3


def test_load_skin_settings_defaults_daily_limit_to_one() -> None:
    settings = load_skin_settings(
        guild_id=111,
        state_dir=Path("/tmp/state"),
        timezone="Europe/Warsaw",
        env={"DISCORD_SKIN_CHANNEL_ID": "222"},
    )

    assert settings.daily_limit == 1


@pytest.mark.parametrize("value", ["", "0", "-3", "abc"])
def test_load_skin_settings_rejects_invalid_channel(value: str) -> None:
    with pytest.raises(SkinConfigError, match="DISCORD_SKIN_CHANNEL_ID must be a positive numeric"):
        load_skin_settings(
            guild_id=111,
            state_dir=Path("/tmp/state"),
            timezone="Europe/Warsaw",
            env={"DISCORD_SKIN_CHANNEL_ID": value},
        )


def test_load_skin_settings_rejects_invalid_timezone() -> None:
    with pytest.raises(SkinConfigError, match="valid IANA timezone"):
        load_skin_settings(
            guild_id=111,
            state_dir=Path("/tmp/state"),
            timezone="Mars/Olympus",
            env={"DISCORD_SKIN_CHANNEL_ID": "222"},
        )


@pytest.mark.parametrize("value", [0, -1])
def test_load_skin_settings_rejects_invalid_daily_limit(value: int) -> None:
    with pytest.raises(SkinConfigError, match="DINUS_DAILY_LIMIT must be a positive integer"):
        load_skin_settings(
            guild_id=111,
            state_dir=Path("/tmp/state"),
            timezone="Europe/Warsaw",
            daily_limit=value,
            env={"DISCORD_SKIN_CHANNEL_ID": "222"},
        )
