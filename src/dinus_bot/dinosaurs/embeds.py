from __future__ import annotations

import re
from pathlib import Path

import discord

from dinus_bot.dinosaurs.content import BasicData, Fact

EMBED_COLOR = 0x8A9A5B  # Moss green.
BASIC_DATA_FIELD_NAME = "Podstawowe dane"


def _basic_data_lines(basic_data: BasicData) -> list[str]:
    lines = [
        f"Czas: {basic_data.time}",
        f"Długość: {basic_data.length}",
    ]
    if basic_data.height is not None:
        lines.append(f"Wysokość: {basic_data.height}")
    lines.extend(
        [
            f"Waga: {basic_data.weight}",
            f"Pokarm: {basic_data.diet}",
        ]
    )
    return lines


def decline_dinosaur_name(display_name: str) -> str:
    name = display_name.strip()
    lowered = name.lower()
    if lowered.endswith("zaur"):
        return f"{name}em"
    if lowered.endswith("a"):
        return f"{name[:-1]}ą"
    if lowered.endswith("k"):
        return f"{name}iem"
    if lowered.endswith("i"):
        return f"{name}m"
    if lowered.endswith(("u", "o", "e", "y")):
        return name
    return f"{name}em"


def format_dinosaur_assignment(display_name: str) -> str:
    return f"**{decline_dinosaur_name(display_name)}**"


def format_dinosaur_identity(display_name: str) -> str:
    return f"Dzisiaj jesteś {format_dinosaur_assignment(display_name)}!!"


def _bold_dinosaur_name(display_name: str, fact_pl: str) -> str:
    pattern = rf"(?<!\w){re.escape(display_name)}\w*"
    match = re.search(pattern, fact_pl, flags=re.IGNORECASE)
    if match is None:
        return fact_pl
    start, end = match.span()
    return f"{fact_pl[:start]}**{fact_pl[start:end]}**{fact_pl[end:]}"


def build_fact_embed(fact: Fact, content_root: Path) -> tuple[discord.Embed, discord.File]:
    image_path = Path(content_root) / fact.image.file
    if not image_path.is_file():
        raise FileNotFoundError(f"Image for {fact.id!r} not found: {image_path}")

    attachment_name = f"{fact.id}{image_path.suffix.lower()}"
    embed = discord.Embed(
        title=format_dinosaur_identity(fact.display_name),
        url=fact.image.source_url,
        description=_bold_dinosaur_name(fact.display_name, fact.fact_pl),
        color=EMBED_COLOR,
    )
    embed.add_field(
        name=BASIC_DATA_FIELD_NAME,
        value="\n".join(_basic_data_lines(fact.basic_data)),
        inline=False,
    )
    embed.set_image(url=f"attachment://{attachment_name}")

    file = discord.File(str(image_path), filename=attachment_name)
    return embed, file
