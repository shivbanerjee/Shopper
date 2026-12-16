"""Help, mention card and friendly errors. By Shivam / Alter Devs"""
import logging

import discord
from discord.ext import commands

from core import db, theme
from core.emojis import E


def help_embed(bot, prefix):
    e = theme.embed(f"{E('book')} Command Center", f"{theme.LINE}\nPrefix here: `{prefix}`")
    icons = {"Shop": "cart", "Admin": "gear", "General": "bolt"}
    for name, cog in bot.cogs.items():
        title = f"{E(icons[name])} {name}"
        lines = []
        for c in cog.get_commands():
            usage = f" {c.usage}" if c.usage else ""
            lines.append(f"`{prefix}{c.name}{usage}`\n╰ {c.help}")
        # an embed field holds 1024 characters, so split long groups
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) > 1000:
                e.add_field(name=title, value=chunk, inline=False)
                chunk = ""
            chunk += line + "\n"
        if chunk:
            e.add_field(name=title, value=chunk, inline=False)
    return e


class General(commands.Cog, name="General"):
    def __init__(self, bot):
        self.bot = bot

    def prefix_for(self, guild):
        return db.get(guild.id, "prefix", "!") if guild else "!"

    @commands.command(name="help", help="Show all commands")
    async def help_command(self, ctx):
        await ctx.send(embed=help_embed(self.bot, self.prefix_for(ctx.guild)))

    @commands.command(help="Check bot speed")
    async def ping(self, ctx):
        await ctx.send(embed=theme.embed(
            f"{E('bolt')} Pong!", f"`{round(self.bot.latency * 1000)} ms`", theme.CRIMSON))

    @commands.command(help="About this bot")
    async def about(self, ctx):
        await ctx.send(embed=theme.embed(
            f"{E('gem')} Alter Shop",
            f"{theme.LINE}\n{E('crown')} Crafted by **Shivam**\n{E('bolt')} Powered by **Alter Devs**"))

    @commands.Cog.listener()
    async def on_message(self, message):
        me = self.bot.user
        if message.author.bot or message.content.strip() not in (f"<@{me.id}>", f"<@!{me.id}>"):
            return
        prefix = self.prefix_for(message.guild)
        e = theme.embed(
            f"{E('gem')} Hey {message.author.display_name}!",
            f"{theme.LINE}\n"
            f"{E('crown')} I am **{me.display_name}**, your AutoBuy assistant.\n\n"
            f"{E('lock')} **Prefix:** `{prefix}`\n"
            f"{E('cart')} **Shop:** `{prefix}shop`\n"
            f"{E('book')} **Commands:** `{prefix}help`\n"
            f"{theme.LINE}")
        e.set_thumbnail(url=me.display_avatar.url)
        await message.reply(embed=e, mention_author=False)

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument,
                              commands.ArgumentParsingError)):
            usage = f"{ctx.clean_prefix}{ctx.command.name} {ctx.command.usage or ''}"
            text = f"Use it like this:\n`{usage.strip()}`"
        elif isinstance(error, commands.NotOwner):
            text = "Only the bot owner can use this."
        elif isinstance(error, commands.NoPrivateMessage):
            text = "Use this inside a server."
        elif isinstance(error, commands.CheckFailure):
            text = str(error)
        else:
            logging.error("Command failed", exc_info=error)
            cause = getattr(error, "original", error)
            if isinstance(cause, discord.Forbidden):
                text = ("I am missing a permission here. Give me **Send Messages**, "
                        "**Embed Links** and **Attach Files**.")
            else:
                text = f"Something went wrong:\n```{str(cause)[:500]}```"
        await ctx.send(embed=theme.fail(text))


async def setup(bot):
    await bot.add_cog(General(bot))
