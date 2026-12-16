"""Alter Shop - AutoBuy bot. By Shivam / Alter Devs"""
import os
import sys
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

from core import db, emojis, theme

load_dotenv(Path(__file__).with_name(".env"))


def get_prefix(bot, message):
    prefix = db.get(message.guild.id, "prefix", "!") if message.guild else "!"
    return commands.when_mentioned_or(prefix)(bot, message)


class AlterShop(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # needed for prefix commands
        super().__init__(
            command_prefix=get_prefix, intents=intents, help_command=None,
            case_insensitive=True, strip_after_prefix=True,
            allowed_mentions=discord.AllowedMentions.none())

    async def setup_hook(self):
        await emojis.load(self)  # before the cogs build any buttons
        for cog in ("shop", "admin", "general"):
            await self.load_extension(f"cogs.{cog}")

    async def on_ready(self):
        print(f"\n  ALTER SHOP is online as {self.user}\n  {theme.BRAND}\n")
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.watching, name="the shop | @ me"))


def main():
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token.startswith("paste_"):
        sys.exit("Put your token in the .env file (copy .env.example to .env).")
    try:
        AlterShop().run(token)
    except discord.LoginFailure:
        sys.exit("Wrong token. Reset it in the Developer Portal and update .env.")
    except discord.PrivilegedIntentsRequired:
        sys.exit("Turn on MESSAGE CONTENT INTENT in Developer Portal > Bot.")


if __name__ == "__main__":
    main()
