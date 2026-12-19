from __future__ import annotations

from pathlib import Path

import discord

from dinus_bot.content import BasicData, Fact

EMBED_COLOR = 0x8A9A5B  # Moss green.
FOOTER_TEXT = "Dinuś · Wikimedia Commons"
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


def build_fact_embed(fact: Fact, content_root: Path) -> tuple[discord.Embed, discord.File]:
    image_path = Path(content_root) / fact.image.file
    if not image_path.is_file():
        raise FileNotFoundError(f"Image for {fact.id!r} not found: {image_path}")

    attachment_name = f"{fact.id}{image_path.suffix.lower()}"
    embed = discord.Embed(
        title=fact.display_name,
        url=fact.image.source_url,
        description=fact.fact_pl,
        color=EMBED_COLOR,
    )
    embed.add_field(
        name=BASIC_DATA_FIELD_NAME,
        value="\n".join(_basic_data_lines(fact.basic_data)),
        inline=False,
    )
    embed.set_author(
        name=f"Ilustracja: {fact.image.author} · {fact.image.license}",
        url=fact.image.license_url,
    )
    embed.set_image(url=f"attachment://{attachment_name}")
    embed.set_footer(text=FOOTER_TEXT)

    file = discord.File(str(image_path), filename=attachment_name)
    return embed, file
