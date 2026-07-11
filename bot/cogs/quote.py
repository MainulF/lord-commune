from __future__ import annotations

import re

import discord
from discord import app_commands
from discord.ext import commands

from bot.config import GUILD_ID
from bot.db import get_connection
from bot.search import QuoteResult, search_split
from bot.views import Paginator

AUTHOR_CHOICES = [
    app_commands.Choice(name="Karl Marx", value="Karl Marx"),
    app_commands.Choice(name="Friedrich Engels", value="Friedrich Engels"),
    app_commands.Choice(name="V. I. Lenin", value="V. I. Lenin"),
]

MAX_DESCRIPTION_LENGTH = 3000
EMBED_COLOR = 0xC1272D


class QuoteCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="quote", description="Search Marx, Engels & Lenin for a quote")
    @app_commands.describe(
        query="Text or phrase to search for",
        author="Filter by author",
        work="Filter by work title",
        year="Filter by publication year",
        exact="Only return literal/exact matches",
    )
    @app_commands.choices(author=AUTHOR_CHOICES)
    async def quote(
        self,
        interaction: discord.Interaction,
        query: str,
        author: app_commands.Choice[str] | None = None,
        work: str | None = None,
        year: str | None = None,
        exact: bool = False,
    ):
        if interaction.guild_id != GUILD_ID:
            await interaction.response.send_message(
                "This bot only operates in its home server.", ephemeral=True
            )
            return

        await interaction.response.defer()

        author_value = author.value if author else None
        with get_connection() as conn:
            results = search_split(
                conn, query, author=author_value, work=work, year=year, exact=exact
            )

        top = results.top
        if top is None:
            await interaction.followup.send(f"No matches found for `{query}`.")
            return

        other_exact = results.exact[1:] if top.match_type == "exact" else results.exact
        other_semantic = results.semantic[1:] if top.match_type == "semantic" else results.semantic

        embed = self._build_embed(top, query)
        view = None
        if other_exact or other_semantic:
            view = OtherMatchesView(
                self, query, other_exact, other_semantic, owner_id=interaction.user.id
            )
        message = await interaction.followup.send(embed=embed, view=view)
        if view:
            view.message = message

    @quote.autocomplete("work")
    async def work_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT title FROM works WHERE title LIKE ? LIMIT 25",
                (f"%{current}%",),
            ).fetchall()
        return [app_commands.Choice(name=row["title"], value=row["title"]) for row in rows]

    def _build_embed(self, result: QuoteResult, query: str) -> discord.Embed:
        text = result.text
        if result.match_type == "exact":
            text = self._highlight(text, query)
        if len(text) > MAX_DESCRIPTION_LENGTH:
            text = text[:MAX_DESCRIPTION_LENGTH].rstrip() + "…"

        title = result.title if not result.section else f"{result.title} — {result.section}"
        embed = discord.Embed(
            title=title,
            description=text,
            url=self._source_link(result),
            color=EMBED_COLOR,
        )
        embed.add_field(name="Author", value=result.author, inline=True)
        match_label = (
            "Exact" if result.match_type == "exact" else f"Semantic ({result.score:.0%})"
        )
        embed.add_field(name="Match type", value=match_label, inline=True)
        footer = f"marxists.org · {result.year}" if result.year else "marxists.org"
        embed.set_footer(text=footer)
        return embed

    @staticmethod
    def _highlight(text: str, query: str) -> str:
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        return pattern.sub(lambda m: f"**{m.group(0)}**", text, count=1)

    @staticmethod
    def _source_link(result: QuoteResult) -> str:
        if result.anchor:
            return f"{result.source_url}#{result.anchor}"
        return result.source_url


class OtherMatchesButton(discord.ui.Button):
    def __init__(self, cog: QuoteCog, query: str, matches: list[QuoteResult], kind: str):
        style = discord.ButtonStyle.primary if kind == "exact" else discord.ButtonStyle.secondary
        super().__init__(label=f"Other {kind} matches ({len(matches)})", style=style)
        self.cog = cog
        self.query = query
        self.matches = matches

    async def callback(self, interaction: discord.Interaction):
        embeds = [self.cog._build_embed(match, self.query) for match in self.matches]
        view = Paginator(embeds, owner_id=interaction.user.id) if len(embeds) > 1 else None
        await interaction.response.send_message(embed=embeds[0], view=view, ephemeral=True)
        if view:
            view.message = await interaction.original_response()


class OtherMatchesView(discord.ui.View):
    def __init__(
        self,
        cog: QuoteCog,
        query: str,
        other_exact: list[QuoteResult],
        other_semantic: list[QuoteResult],
        owner_id: int,
        timeout: float = 180,
    ):
        super().__init__(timeout=timeout)
        self.owner_id = owner_id
        self.message: discord.Message | None = None
        if other_exact:
            self.add_item(OtherMatchesButton(cog, query, other_exact, "exact"))
        if other_semantic:
            self.add_item(OtherMatchesButton(cog, query, other_semantic, "semantic"))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message("This isn't your search result.", ephemeral=True)
        return False

    async def on_timeout(self) -> None:
        if self.message is None:
            return
        for item in self.children:
            item.disabled = True
        try:
            await self.message.edit(view=self)
        except discord.HTTPException:
            pass


async def setup(bot: commands.Bot):
    await bot.add_cog(QuoteCog(bot))
