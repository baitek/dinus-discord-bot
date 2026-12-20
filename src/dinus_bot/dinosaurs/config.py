from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
DEFAULT_TIMEZONE = "Europe/Warsaw"
DEFAULT_DAILY_LIMIT = 1


class ConfigError(ValueError):
    """Raised when the runtime configuration is invalid."""


@dataclass(frozen=True, slots=True)
class Settings:
    token: str
    guild_id: int
    channel_id: int
    state_dir: Path
    log_level: str = "INFO"
    timezone: str = DEFAULT_TIMEZONE
    daily_limit: int = DEFAULT_DAILY_LIMIT


def _parse_snowflake(value: str, name: str) -> int:
    text = value.strip()
    if not text.isdigit() or int(text) <= 0:
        raise ConfigError(f"{name} must be a positive numeric Discord ID")
    return int(text)


def default_state_dir(env: Mapping[str, str] | None = None) -> Path:
    values = os.environ if env is None else env
    xdg_state_home = (values.get("XDG_STATE_HOME") or "").strip()
    base = Path(xdg_state_home).expanduser() if xdg_state_home else Path.home() / ".local" / "state"
    return base / "dinus-bot"


def resolve_content_root(explicit: Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    values = os.environ if env is None else env
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    configured = (values.get("DINUS_CONTENT_ROOT") or "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path.cwd().resolve()


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    values = os.environ if env is None else env

    token = (values.get("DISCORD_BOT_TOKEN") or "").strip()
    if not token:
        raise ConfigError("DISCORD_BOT_TOKEN is required")

    guild_id = _parse_snowflake(values.get("DISCORD_GUILD_ID", ""), "DISCORD_GUILD_ID")
    channel_id = _parse_snowflake(
        values.get("DISCORD_DINUS_CHANNEL_ID", ""),
        "DISCORD_DINUS_CHANNEL_ID",
    )
    state_dir_value = (values.get("DINUS_STATE_DIR") or "").strip()
    state_dir = Path(state_dir_value).expanduser() if state_dir_value else default_state_dir(values)

    timezone_name = (values.get("DINUS_TIMEZONE") or "").strip() or DEFAULT_TIMEZONE
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ConfigError("DINUS_TIMEZONE must be a valid IANA timezone name") from exc

    log_level = (values.get("DINUS_LOG_LEVEL") or "INFO").strip().upper()
    if log_level not in VALID_LOG_LEVELS:
        allowed = ", ".join(sorted(VALID_LOG_LEVELS))
        raise ConfigError(f"DINUS_LOG_LEVEL must be one of: {allowed}")

    daily_limit_text = (values.get("DINUS_DAILY_LIMIT") or "").strip() or str(DEFAULT_DAILY_LIMIT)
    if not daily_limit_text.isdigit() or int(daily_limit_text) <= 0:
        raise ConfigError("DINUS_DAILY_LIMIT must be a positive integer")
    daily_limit = int(daily_limit_text)

    return Settings(
        token=token,
        guild_id=guild_id,
        channel_id=channel_id,
        state_dir=state_dir,
        log_level=log_level,
        timezone=timezone_name,
        daily_limit=daily_limit,
    )
