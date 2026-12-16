"""Owner and admin commands. By Shivam / Alter Devs"""
import io
import re
from decimal import Decimal, InvalidOperation

import discord
from discord.ext import commands
from PIL import Image

from cogs.shop import qr_path
from core import db, theme
from core.emojis import E


def admin():
    async def check(ctx):
        if await ctx.bot.is_owner(ctx.author) or ctx.author.guild_permissions.administrator:
            return True
        raise commands.CheckFailure("Only the bot owner or a server admin can do this.")
    return commands.check(check)


class Admin(commands.Cog, name="Admin"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_check(self, ctx):
        if ctx.guild is None:
            raise commands.NoPrivateMessage()
        return True

    @commands.command(help="Change the prefix", usage="<new prefix>")
    @admin()
    async def setprefix(self, ctx, prefix: str):
        if len(prefix) > 5 or "@" in prefix or "`" in prefix:
            return await ctx.send(embed=theme.fail("Use 1 to 5 characters, without @ or `."))
        db.put(ctx.guild.id, "prefix", prefix)
        await ctx.send(embed=theme.ok(f"New prefix: `{prefix}`\nTry `{prefix}help`"))

    # Money settings are for the bot owner only.
    @commands.command(help="Set your UPI ID", usage="<upi id> [name]")
    @commands.is_owner()
    async def setupi(self, ctx, upi: str, *, name: str = "Shop"):
        if not re.fullmatch(r"[\w.\-]{2,}@[A-Za-z][A-Za-z0-9.\-]+", upi):
            return await ctx.send(embed=theme.fail("That does not look like a UPI ID."))
        db.put(ctx.guild.id, "upi", upi)
        db.put(ctx.guild.id, "upiname", name)
        await ctx.send(embed=theme.ok(f"UPI set to `{upi}` ({name})."))

    @commands.command(help="Use your own QR (attach the image)")
    @commands.is_owner()
    async def setqr(self, ctx):
        if not ctx.message.attachments:
            return await ctx.send(embed=theme.fail("Attach your QR image to the command."))
        try:
            data = await ctx.message.attachments[0].read()
            Image.open(io.BytesIO(data)).convert("RGB").save(qr_path(ctx.guild.id), "PNG")
        except (OSError, discord.HTTPException):
            return await ctx.send(embed=theme.fail("I could not read that image."))
        await ctx.send(embed=theme.ok("Your QR is saved and will be shown on approval."))

    @commands.command(help="Remove your QR and use the UPI ID")
    @commands.is_owner()
    async def delqr(self, ctx):
        qr_path(ctx.guild.id).unlink(missing_ok=True)
        await ctx.send(embed=theme.ok("Custom QR removed."))

    @commands.command(help="Add or update a product",
                      usage='"<name>" <price> <min> <max> [emoji]')
    @commands.is_owner()
    async def addproduct(self, ctx, name: str, price: str, low: int, high: int,
                         emoji: str = "📦"):
        try:
            value = Decimal(price)
            good = value.is_finite() and 0 < value <= 100000
        except InvalidOperation:
            good = False
        if not good or not 1 <= low <= high <= 1_000_000 or not 1 <= len(name) <= 80:
            return await ctx.send(embed=theme.fail(
                "Check the values: price above 0, 1 ≤ min ≤ max ≤ 1,000,000."))
        custom = discord.PartialEmoji.from_str(emoji)
        if custom.id is None and emoji.isascii():
            return await ctx.send(embed=theme.fail("The last value must be an emoji."))
        exists = db.one("SELECT 1 FROM products WHERE guild=? AND name=?", ctx.guild.id, name)
        if not exists and len(db.products(ctx.guild.id)) >= 25:
            return await ctx.send(embed=theme.fail("Discord menus allow 25 products."))
        db.run("INSERT INTO products (guild,name,price,min,max,emoji) VALUES (?,?,?,?,?,?) "
               "ON CONFLICT(guild,name) DO UPDATE SET price=excluded.price, "
               "min=excluded.min, max=excluded.max, emoji=excluded.emoji",
               ctx.guild.id, name, format(value, "f"), low, high, emoji)
        await ctx.send(embed=theme.ok(
            f"{E('box') if emoji == '📦' else emoji} **{name}** • ₹{value:f} each • {low:,} to {high:,}"))

    @commands.command(help="Remove a product", usage="<name>")
    @commands.is_owner()
    async def delproduct(self, ctx, *, name: str):
        cur = db.run("DELETE FROM products WHERE guild=? AND name=?",
                     ctx.guild.id, name.strip('"'))
        await ctx.send(embed=theme.ok("Product removed.") if cur.rowcount
                       else theme.fail("No product with that name."))

    @commands.command(help="Category for order tickets", usage="<category name>")
    @admin()
    async def setcategory(self, ctx, *, category: discord.CategoryChannel):
        db.put(ctx.guild.id, "category", category.id)
        await ctx.send(embed=theme.ok(f"Tickets will open in **{category.name}**."))

    @commands.command(help="Channel for sales logs", usage="#channel")
    @commands.is_owner()
    async def setlog(self, ctx, channel: discord.TextChannel):
        db.put(ctx.guild.id, "log", channel.id)
        await ctx.send(embed=theme.ok(f"Logs go to {channel.mention}."))

    @commands.command(help="Sales dashboard")
    @commands.is_owner()
    async def stats(self, ctx):
        row = db.one("SELECT COUNT(*) n, COALESCE(SUM(amount),0) total FROM orders "
                     "WHERE guild=? AND status='paid'", ctx.guild.id)
        waiting = db.one("SELECT COUNT(*) n FROM orders WHERE guild=? AND status IN (?,?)",
                         ctx.guild.id, *db.OPEN)
        e = theme.embed(f"{E('chart')} Sales Dashboard", theme.LINE, theme.CRIMSON)
        e.add_field(name=f"{E('check')} Paid orders", value=str(row["n"]))
        e.add_field(name=f"{E('money')} Revenue", value=theme.rupees(row["total"]))
        e.add_field(name=f"{E('wait')} Open", value=str(waiting["n"]))
        await ctx.send(embed=e)

    @commands.command(help="Delete this order ticket")
    async def close(self, ctx):
        o = db.one("SELECT * FROM orders WHERE channel=?", ctx.channel.id)
        if not o:
            return await ctx.send(embed=theme.fail("This is not an order ticket."))
        if not await ctx.bot.is_owner(ctx.author):
            return await ctx.send(embed=theme.fail("Only the shop owner can close tickets."))
        for status in db.OPEN:
            db.move(o["id"], status, "cancelled")
        await ctx.channel.delete(reason=f"Order {o['id']} closed")


async def setup(bot):
    await bot.add_cog(Admin(bot))
