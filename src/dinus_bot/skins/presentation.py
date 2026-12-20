from __future__ import annotations

from datetime import date
from pathlib import Path

import discord

from dinus_bot.skins.catalog import Skin

SKIN_EMBED_COLOR = 0xFF4655  # Valorant red.
MISSING_VALUE = "brak danych"
# Discord footers do not render Markdown, so the bold label uses Unicode bold characters.
BOLD_DATA_WYDANIA_LABEL = "𝗗𝗮𝘁𝗮 𝘄𝘆𝗱𝗮𝗻𝗶𝗮:"
POLISH_MONTHS = (
    "stycznia",
    "lutego",
    "marca",
    "kwietnia",
    "maja",
    "czerwca",
    "lipca",
    "sierpnia",
    "września",
    "października",
    "listopada",
    "grudnia",
)
WEAPON_INSTRUMENTAL = {
    "ares": "aresem",
    "bandit": "banditem",
    "bucky": "buckym",
    "bulldog": "bulldogiem",
    "classic": "classiciem",
    "frenzy": "frenzym",
    "ghost": "ghostem",
    "guardian": "guardianem",
    "judge": "judgem",
    "marshal": "marshalem",
    "odin": "odinem",
    "operator": "operatorem",
    "outlaw": "outlawem",
    "phantom": "phantomem",
    "sheriff": "sheriffem",
    "shorty": "shortym",
    "spectre": "spectrą",
    "stinger": "stingerem",
    "vandal": "vandalem",
    "warden": "wardenem",
}


def format_release_date(value: date | None) -> str:
    if value is None:
        return MISSING_VALUE
    return f"{value.day} {POLISH_MONTHS[value.month - 1]} {value.year}"


def _format_skin_label(skin: Skin) -> str:
    skin_name, separator, weapon_name = skin.display_name.strip().rpartition(" ")
    weapon_key = weapon_name.lower()
    if not separator or not skin_name.strip() or weapon_key not in WEAPON_INSTRUMENTAL:
        raise ValueError(f"Unsupported weapon name in skin display name {skin.display_name!r}")
    instrumental = WEAPON_INSTRUMENTAL[weapon_key]
    instrumental = instrumental[0].upper() + instrumental[1:]
    return f"{instrumental} {skin_name.strip()}"


def format_skin_assignment(skin: Skin) -> str:
    return f"**{_format_skin_label(skin)}**"


def format_skin_identity(skin: Skin) -> str:
    return f"Dzisiaj jesteś {format_skin_assignment(skin)}!!"


def build_skin_embed(skin: Skin, content_root: Path) -> tuple[discord.Embed, discord.File]:
    image_path = Path(content_root) / skin.image.file
    if not image_path.is_file():
        raise FileNotFoundError(f"Image for skin {skin.id!r} not found: {image_path}")

    attachment_name = f"{skin.id}{image_path.suffix.lower()}"
    embed = discord.Embed(
        description=format_skin_identity(skin),
        color=SKIN_EMBED_COLOR,
    )
    embed.set_image(url=f"attachment://{attachment_name}")
    embed.set_footer(
        text=f"{BOLD_DATA_WYDANIA_LABEL} {format_release_date(skin.release_date)}",
    )

    file = discord.File(str(image_path), filename=attachment_name)
    return embed, file
