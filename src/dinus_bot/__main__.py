from __future__ import annotations

import logging
import sys

import discord

from dinus_bot.dinosaurs.bot import DinusBot
from dinus_bot.dinosaurs.config import ConfigError, load_settings, resolve_content_root
from dinus_bot.dinosaurs.content import CatalogError, check_content
from dinus_bot.dinosaurs.daily import DailyClaimError, DailyClaims
from dinus_bot.dinosaurs.deck import DeckError, FactDeck
from dinus_bot.skins.catalog import SkinCatalogError, check_skin_content
from dinus_bot.skins.config import SkinConfigError, load_skin_settings
from dinus_bot.skins.feature import SkinFeature
from dinus_bot.skins.state import SkinClaims, SkinDeck, SkinStateError


def main() -> int:
    try:
        settings = load_settings()
        skin_settings = load_skin_settings(
            guild_id=settings.guild_id,
            state_dir=settings.state_dir,
            timezone=settings.timezone,
            daily_limit=settings.daily_limit,
        )
    except (ConfigError, SkinConfigError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    if skin_settings.channel_id == settings.channel_id:
        print(
            "Configuration error: DISCORD_SKIN_CHANNEL_ID must differ from DISCORD_DINUS_CHANNEL_ID",
            file=sys.stderr,
        )
        return 2

    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    content_root = resolve_content_root()
    try:
        catalog = check_content(content_root)
        skin_catalog = check_skin_content(content_root)
        deck = FactDeck.load(settings.state_dir)
        daily_claims = DailyClaims.load(settings.state_dir)
        skin_deck = SkinDeck.load(settings.state_dir)
        skin_claims = SkinClaims.load(settings.state_dir)
    except (
        CatalogError,
        SkinCatalogError,
        DailyClaimError,
        DeckError,
        SkinStateError,
        OSError,
    ) as exc:
        logger.error("Startup failed: %s", exc)
        return 1

    ready_count = len(catalog.ready_facts)
    if ready_count == 0:
        logger.error("No ready facts in the catalog; add content before starting the bot")
        return 1

    logger.info(
        "Starting Dinuś with %d ready fact(s), %d skin(s), and a daily limit of %d per user; "
        "content root %s; state dir %s",
        ready_count,
        skin_catalog.count,
        settings.daily_limit,
        content_root,
        settings.state_dir,
    )
    bot = DinusBot(
        settings=settings,
        catalog=catalog,
        content_root=content_root,
        deck=deck,
        daily_claims=daily_claims,
    )
    skin_feature = SkinFeature(
        settings=skin_settings,
        catalog=skin_catalog,
        content_root=content_root,
        deck=skin_deck,
        daily_claims=skin_claims,
    )
    skin_feature.register(bot.tree, discord.Object(id=settings.guild_id))
    try:
        bot.run(settings.token, log_handler=None)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
