from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_DAILY_LIMIT = 1


class SkinConfigError(ValueError):
    """Raised when the Valorant skin feature configuration is invalid."""


@dataclass(frozen=True, slots=True)
class SkinSettings:
    guild_id: int
    channel_id: int
    state_dir: Path
    timezone: str
    daily_limit: int = DEFAULT_DAILY_LIMIT


def load_skin_settings(
    *,
    guild_id: int,
    state_dir: Path,
    timezone: str,
    daily_limit: int = DEFAULT_DAILY_LIMIT,
    env: Mapping[str, str] | None = None,
) -> SkinSettings:
    values = os.environ if env is None else env
    channel_text = (values.get("DISCORD_SKIN_CHANNEL_ID") or "").strip()
    if not channel_text.isdigit() or int(channel_text) <= 0:
        raise SkinConfigError("DISCORD_SKIN_CHANNEL_ID must be a positive numeric Discord ID")
    if daily_limit <= 0:
        raise SkinConfigError("DINUS_DAILY_LIMIT must be a positive integer")
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise SkinConfigError("DINUS_TIMEZONE must be a valid IANA timezone name") from exc
    return SkinSettings(
        guild_id=guild_id,
        channel_id=int(channel_text),
        state_dir=Path(state_dir),
        timezone=timezone,
        daily_limit=daily_limit,
    )
