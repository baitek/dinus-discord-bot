from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from dinus_bot.dinosaurs.config import Settings
from dinus_bot.dinosaurs.content import Catalog, Fact
from dinus_bot.dinosaurs.daily import DailyClaims
from dinus_bot.dinosaurs.deck import FactDeck
from dinus_bot.dinosaurs.embeds import (
    build_fact_embed,
    format_dinosaur_assignment,
    format_dinosaur_identity,
)

logger = logging.getLogger(__name__)

COMMAND_NAME = "dinuś"
COMMAND_DESCRIPTION = "jakim dinozaurem dzisiaj jesteś??"
REJECTION_DELETE_AFTER = 5.0


class DinusBot(commands.Bot):
    def __init__(
        self,
        *,
        settings: Settings,
        catalog: Catalog,
        content_root: Path,
        deck: FactDeck,
        daily_claims: DailyClaims,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=discord.Intents(guilds=True),
            help_command=None,
        )
        self.settings = settings
        self.catalog = catalog
        self.content_root = Path(content_root)
        self.deck = deck
        self.daily_claims = daily_claims
        self.timezone = ZoneInfo(settings.timezone)
        self._now = now or (lambda: datetime.now(self.timezone))
        self.facts_by_id: dict[str, Fact] = {fact.id: fact for fact in catalog.ready_facts}
        self._draw_lock = asyncio.Lock()
        self.tree.on_error = self.on_app_command_error

        guild = discord.Object(id=settings.guild_id)

        @self.tree.command(name=COMMAND_NAME, description=COMMAND_DESCRIPTION, guild=guild)
        async def dinuś(interaction: discord.Interaction) -> None:
            await self.handle_command(interaction)

    async def setup_hook(self) -> None:
        guild = discord.Object(id=self.settings.guild_id)
        synced = await self.tree.sync(guild=guild)
        logger.info("Synced %d guild command(s)", len(synced))

    async def on_ready(self) -> None:
        logger.info("Logged in as %s (id=%s)", self.user, getattr(self.user, "id", None))

    def _today(self) -> str:
        return self._now().astimezone(self.timezone).date().isoformat()

    def _daily_limit_message(self, fact_ids: tuple[str, ...]) -> str:
        if len(fact_ids) == 1:
            existing_fact = self.facts_by_id.get(fact_ids[0])
            if existing_fact is not None:
                return format_dinosaur_identity(existing_fact.display_name)
            return "Dziś już jesteś dinozaurem. Nie wiem jakim, ale wiem, że jesteś."
        facts = [self.facts_by_id[fact_id] for fact_id in fact_ids if fact_id in self.facts_by_id]
        if facts:
            assignments = ", ".join(format_dinosaur_assignment(fact.display_name) for fact in facts)
            return f"Wykorzystano dzienny limit. Twoje dzisiejsze dinozaury: {assignments}."
        return "Wykorzystano dzienny limit dinozaurów."

    async def handle_command(self, interaction: discord.Interaction) -> None:
        if (
            interaction.guild_id != self.settings.guild_id
            or interaction.channel_id != self.settings.channel_id
        ):
            await interaction.response.send_message(
                f"**/dinuś** działa tylko na kanale <#{self.settings.channel_id}>.",
                ephemeral=True,
                delete_after=REJECTION_DELETE_AFTER,
            )
            return

        today = self._today()
        user_id = interaction.user.id
        result: tuple[str, discord.Embed, discord.File] | None = None
        error_message: str | None = None

        async with self._draw_lock:
            existing_ids = self.daily_claims.claimed_facts(today, user_id)
            if len(existing_ids) >= self.settings.daily_limit:
                error_message = self._daily_limit_message(existing_ids)
            else:
                try:
                    fact_id = self.deck.draw(self.facts_by_id.keys())
                except Exception:
                    logger.exception("Could not draw a daily fact")
                    error_message = "Nie udało się teraz wylosować dinozaura. Co za debil to programował lol"
                else:
                    fact = self.facts_by_id[fact_id]
                    try:
                        embed, file = build_fact_embed(
                            fact,
                            self.content_root,
                        )
                        self.daily_claims.record(today, user_id, fact_id)
                    except Exception:
                        logger.exception("Could not prepare daily fact %s", fact_id)
                        error_message = (
                            "Nie udało się teraz opublikować dinozaura. Co za debil to programował lol"
                        )
                    else:
                        result = (fact_id, embed, file)

        if error_message is not None:
            await interaction.response.send_message(error_message, ephemeral=True)
            return

        assert result is not None
        fact_id, embed, file = result
        try:
            await interaction.response.send_message(embed=embed, file=file)
        except Exception:
            logger.exception("Could not publish daily fact %s", fact_id)
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    "Nie udało się teraz opublikować dinozaura. Co za debil to programował lol",
                    ephemeral=True,
                )
            return

        logger.info(
            "Published daily fact %s for user %s in channel %s",
            fact_id,
            user_id,
            interaction.channel_id,
        )

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        logger.error(
            "Slash command error for interaction %s",
            getattr(interaction, "id", None),
            exc_info=(type(error), error, error.__traceback__),
        )
