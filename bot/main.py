import logging

import discord
from discord.ext import commands

from bot.config import DISCORD_TOKEN, GUILD_ID

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("lord_commune")

INTENTS = discord.Intents.default()
INTENTS.message_content = False


class LordCommune(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=commands.when_mentioned, intents=INTENTS, help_command=None)

    async def setup_hook(self):
        await self.load_extension("bot.cogs.quote")
        await self.load_extension("bot.cogs.library")
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)
        log.info("Commands synced to guild %s", GUILD_ID)

    async def on_ready(self):
        log.info("Logged in as %s (%s)", self.user, self.user.id)

    async def on_guild_join(self, guild: discord.Guild):
        if guild.id != GUILD_ID:
            log.warning("Joined unauthorized guild %s (%s) - leaving", guild.name, guild.id)
            await guild.leave()


def main():
    bot = LordCommune()
    bot.run(DISCORD_TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
