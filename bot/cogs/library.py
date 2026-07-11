from __future__ import annotations

import sqlite3

import discord
from discord import app_commands
from discord.ext import commands

from bot.config import GUILD_ID
from bot.db import get_connection
from bot.views import Paginator

AUTHOR_CHOICES = [
    app_commands.Choice(name="Karl Marx", value="Karl Marx"),
    app_commands.Choice(name="Friedrich Engels", value="Friedrich Engels"),
    app_commands.Choice(name="V. I. Lenin", value="V. I. Lenin"),
]

EMBED_COLOR = 0xC1272D
WORKS_PER_PAGE = 15


class LibraryCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="library", description="Browse all titles in the archive")
    @app_commands.describe(author="Filter by author")
    @app_commands.choices(author=AUTHOR_CHOICES)
    async def library(
        self,
        interaction: discord.Interaction,
        author: app_commands.Choice[str] | None = None,
    ):
        if interaction.guild_id != GUILD_ID:
            await interaction.response.send_message(
                "This bot only operates in its home server.", ephemeral=True
            )
            return

        await interaction.response.defer()

        with get_connection() as conn:
            rows = self._fetch_rows(conn, author.value if author else None)

        if not rows:
            await interaction.followup.send("No works found.")
            return

        embeds = self._build_embeds(rows, author.value if author else None)
        view = Paginator(embeds, owner_id=interaction.user.id) if len(embeds) > 1 else None
        message = await interaction.followup.send(embed=embeds[0], view=view)
        if view:
            view.message = message

    @staticmethod
    def _fetch_rows(conn: sqlite3.Connection, author_filter: str | None) -> list[sqlite3.Row]:
        sql = "SELECT author, title, year FROM works"
        params: list = []
        if author_filter:
            sql += " WHERE author = ?"
            params.append(author_filter)
        sql += " ORDER BY author, year IS NULL, year, title"
        return conn.execute(sql, params).fetchall()

    @staticmethod
    def _build_embeds(rows: list[sqlite3.Row], author_filter: str | None) -> list[discord.Embed]:
        pages = [rows[i : i + WORKS_PER_PAGE] for i in range(0, len(rows), WORKS_PER_PAGE)]
        title = f"Library — {author_filter}" if author_filter else "Library — All authors"

        embeds = []
        for page_num, page_rows in enumerate(pages, start=1):
            lines: list[str] = []
            current_author = None
            for row in page_rows:
                if row["author"] != current_author:
                    current_author = row["author"]
                    lines.append(f"\n**{current_author}**")
                year = f" ({row['year']})" if row["year"] else ""
                lines.append(f"- {row['title']}{year}")

            embed = discord.Embed(
                title=title,
                description="\n".join(lines).strip(),
                color=EMBED_COLOR,
            )
            embed.set_footer(text=f"{len(rows)} works total · page {page_num}/{len(pages)}")
            embeds.append(embed)
        return embeds


async def setup(bot: commands.Bot):
    await bot.add_cog(LibraryCog(bot))
