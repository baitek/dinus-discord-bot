from __future__ import annotations

from pathlib import Path

import pytest

from dinus_bot.dinosaurs.config import ConfigError, default_state_dir, load_settings, resolve_content_root

VALID_ENV = {
    "DISCORD_BOT_TOKEN": "  secret-token  ",
    "DISCORD_GUILD_ID": "123456789012345678",
    "DISCORD_DINUS_CHANNEL_ID": "987654321098765432",
    "DINUS_STATE_DIR": "/tmp/dinus-state",
    "DINUS_LOG_LEVEL": "debug",
}


def test_load_settings_valid() -> None:
    settings = load_settings(VALID_ENV)
    assert settings.token == "secret-token"
    assert settings.guild_id == 123456789012345678
    assert settings.channel_id == 987654321098765432
    assert settings.state_dir == Path("/tmp/dinus-state")
    assert settings.log_level == "DEBUG"
    assert settings.timezone == "Europe/Warsaw"
    assert settings.daily_limit == 1


@pytest.mark.parametrize(
    "key,value,match",
    [
        ("DISCORD_BOT_TOKEN", "", "DISCORD_BOT_TOKEN is required"),
        ("DISCORD_GUILD_ID", "", "DISCORD_GUILD_ID must be a positive numeric"),
        ("DISCORD_GUILD_ID", "abc", "DISCORD_GUILD_ID must be a positive numeric"),
        ("DISCORD_DINUS_CHANNEL_ID", "0", "DISCORD_DINUS_CHANNEL_ID must be a positive numeric"),
        ("DISCORD_DINUS_CHANNEL_ID", "-5", "DISCORD_DINUS_CHANNEL_ID must be a positive numeric"),
        ("DINUS_TIMEZONE", "Mars/Olympus", "DINUS_TIMEZONE must be a valid IANA timezone name"),
        ("DINUS_LOG_LEVEL", "LOUD", "DINUS_LOG_LEVEL must be one of"),
        ("DINUS_DAILY_LIMIT", "0", "DINUS_DAILY_LIMIT must be a positive integer"),
        ("DINUS_DAILY_LIMIT", "-2", "DINUS_DAILY_LIMIT must be a positive integer"),
        ("DINUS_DAILY_LIMIT", "abc", "DINUS_DAILY_LIMIT must be a positive integer"),
        ("DINUS_DAILY_LIMIT", "1.5", "DINUS_DAILY_LIMIT must be a positive integer"),
    ],
)
def test_load_settings_rejects_invalid_values(key: str, value: str, match: str) -> None:
    env = dict(VALID_ENV)
    env[key] = value
    with pytest.raises(ConfigError, match=match):
        load_settings(env)


def test_load_settings_does_not_accept_legacy_channel_variable() -> None:
    env = {key: value for key, value in VALID_ENV.items() if key != "DISCORD_DINUS_CHANNEL_ID"}
    env["DISCORD_CHANNEL_ID"] = "987654321098765432"
    with pytest.raises(ConfigError, match="DISCORD_DINUS_CHANNEL_ID must be a positive numeric"):
        load_settings(env)


def test_load_settings_uses_custom_timezone() -> None:
    env = dict(VALID_ENV)
    env["DINUS_TIMEZONE"] = "Europe/Paris"
    assert load_settings(env).timezone == "Europe/Paris"


def test_load_settings_uses_custom_daily_limit() -> None:
    env = dict(VALID_ENV)
    env["DINUS_DAILY_LIMIT"] = " 3 "
    assert load_settings(env).daily_limit == 3


def test_load_settings_blank_daily_limit_uses_default() -> None:
    env = dict(VALID_ENV)
    env["DINUS_DAILY_LIMIT"] = " "
    assert load_settings(env).daily_limit == 1


def test_default_state_dir_uses_xdg_state_home() -> None:
    assert default_state_dir({"XDG_STATE_HOME": "/tmp/xdg-state"}) == Path("/tmp/xdg-state/dinus-bot")
    assert default_state_dir({}) == Path.home() / ".local/state/dinus-bot"


def test_state_dir_defaults_when_env_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    env = {key: value for key, value in VALID_ENV.items() if key != "DINUS_STATE_DIR"}
    settings = load_settings(env)
    assert settings.state_dir == tmp_path / ".local/state/dinus-bot"


def test_resolve_content_root_explicit_env_and_cwd(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    explicit = tmp_path / "explicit"
    configured = tmp_path / "configured"
    cwd = tmp_path / "cwd"
    for directory in (explicit, configured, cwd):
        directory.mkdir()

    assert resolve_content_root(explicit, {"DINUS_CONTENT_ROOT": str(configured)}) == explicit.resolve()
    assert resolve_content_root(None, {"DINUS_CONTENT_ROOT": str(configured)}) == configured.resolve()

    monkeypatch.chdir(cwd)
    assert resolve_content_root(None, {}) == cwd.resolve()
