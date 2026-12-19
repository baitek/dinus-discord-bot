from __future__ import annotations

import logging
import sys

from dinus_bot.bot import DinusBot
from dinus_bot.config import ConfigError, load_settings, resolve_content_root
from dinus_bot.content import CatalogError, check_content
from dinus_bot.daily import DailyClaimError, DailyClaims
from dinus_bot.deck import DeckError, FactDeck


def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    content_root = resolve_content_root()
    try:
        catalog = check_content(content_root)
        deck = FactDeck.load(settings.state_dir)
        daily_claims = DailyClaims.load(settings.state_dir)
    except (CatalogError, DailyClaimError, DeckError, OSError) as exc:
        logger.error("Startup failed: %s", exc)
        return 1

    ready_count = len(catalog.ready_facts)
    if ready_count == 0:
        logger.error("No ready facts in the catalog; add content before starting the bot")
        return 1

    logger.info(
        "Starting Dinuś with %d ready fact(s); content root %s; state dir %s",
        ready_count,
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
    try:
        bot.run(settings.token, log_handler=None)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
