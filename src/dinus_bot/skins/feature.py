from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import discord
from discord import app_commands

from dinus_bot.skins.catalog import Skin, SkinCatalog
from dinus_bot.skins.config import SkinSettings
from dinus_bot.skins.presentation import (
    build_skin_embed,
    format_skin_assignment,
    format_skin_identity,
)
from dinus_bot.skins.state import SkinClaims, SkinDeck

logger = logging.getLogger(__name__)

SKIN_COMMAND_NAME = "gun"
SKIN_COMMAND_DESCRIPTION = "jakim bronią z Valoranta dzisiaj jesteś??"
REJECTION_DELETE_AFTER = 5.0


class SkinFeature:
    def __init__(
        self,
        *,
        settings: SkinSettings,
        catalog: SkinCatalog,
        content_root: Path,
        deck: SkinDeck,
        daily_claims: SkinClaims,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.settings = settings
        self.catalog = catalog
        self.content_root = Path(content_root)
        self.deck = deck
        self.daily_claims = daily_claims
        self.timezone = ZoneInfo(settings.timezone)
        self._now = now or (lambda: datetime.now(self.timezone))
        self.skins_by_id: dict[str, Skin] = {skin.id: skin for skin in catalog.entries}
        self._draw_lock = asyncio.Lock()

    def register(self, tree: app_commands.CommandTree, guild: discord.Object) -> None:
        @tree.command(name=SKIN_COMMAND_NAME, description=SKIN_COMMAND_DESCRIPTION, guild=guild)
        async def skin_command(interaction: discord.Interaction) -> None:
            await self.handle_command(interaction)

    def _today(self) -> str:
        return self._now().astimezone(self.timezone).date().isoformat()

    def _daily_limit_message(self, skin_ids: tuple[str, ...]) -> str:
        if len(skin_ids) == 1:
            existing_skin = self.skins_by_id.get(skin_ids[0])
            if existing_skin is not None:
                return format_skin_identity(existing_skin)
            return "Dziś już jesteś skinem. Nie wiem jakim, ale wiem, że jesteś."
        skins = [self.skins_by_id[skin_id] for skin_id in skin_ids if skin_id in self.skins_by_id]
        if skins:
            assignments = ", ".join(format_skin_assignment(skin) for skin in skins)
            return f"Wykorzystano dzienny limit. Twoje dzisiejsze skiny: {assignments}."
        return "Wykorzystano dzienny limit skinów."

    async def handle_command(self, interaction: discord.Interaction) -> None:
        if (
            interaction.guild_id != self.settings.guild_id
            or interaction.channel_id != self.settings.channel_id
        ):
            await interaction.response.send_message(
                f"**/gun** działa tylko na kanale <#{self.settings.channel_id}>.",
                ephemeral=True,
                delete_after=REJECTION_DELETE_AFTER,
            )
            return

        today = self._today()
        user_id = interaction.user.id
        result: tuple[str, discord.Embed, discord.File] | None = None
        error_message: str | None = None

        async with self._draw_lock:
            existing_ids = self.daily_claims.claimed_skins(today, user_id)
            if len(existing_ids) >= self.settings.daily_limit:
                error_message = self._daily_limit_message(existing_ids)
            else:
                try:
                    skin_id = self.deck.draw(self.skins_by_id.keys())
                except Exception:
                    logger.exception("Could not draw a daily skin")
                    error_message = "Nie udało się teraz wylosować skina. Co za debil to programował lol"
                else:
                    skin = self.skins_by_id[skin_id]
                    try:
                        embed, file = build_skin_embed(skin, self.content_root)
                        self.daily_claims.record(today, user_id, skin_id)
                    except Exception:
                        logger.exception("Could not prepare daily skin %s", skin_id)
                        error_message = (
                            "Nie udało się teraz opublikować skina. Co za debil to programował lol"
                        )
                    else:
                        result = (skin_id, embed, file)

        if error_message is not None:
            await interaction.response.send_message(error_message, ephemeral=True)
            return

        assert result is not None
        skin_id, embed, file = result
        try:
            await interaction.response.send_message(embed=embed, file=file)
        except Exception:
            logger.exception("Could not publish daily skin %s", skin_id)
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    "Nie udało się teraz opublikować skina. Co za debil to programował lol",
                    ephemeral=True,
                )
            return

        logger.info(
            "Published daily skin %s for user %s in channel %s",
            skin_id,
            user_id,
            interaction.channel_id,
        )
