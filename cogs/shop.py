"""Shop panel, tickets and the payment flow. By Shivam / Alter Devs"""
import io
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlencode

import discord
import qrcode
from discord.ext import commands

from core import db, theme
from core.emojis import E

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PING = discord.AllowedMentions(users=True, roles=False, everyone=False)


def qr_path(guild):
    return db.DATA / f"qr_{guild}.png"


def can_take_payment(guild):
    return qr_path(guild).exists() or bool(db.get(guild, "upi"))


def order_embed(o, title, color):
    e = theme.embed(title, theme.LINE, color)
    e.add_field(name=f"{E('receipt')} Order", value=f"#{o['id']}")
    e.add_field(name=f"{E('user')} Buyer", value=f"<@{o['buyer']}>")
    e.add_field(name=f"{E('box')} Product", value=o["product"])
    e.add_field(name=f"{E('cart')} Quantity", value=f"{o['qty']:,}")
    e.add_field(name=f"{E('money')} Amount", value=f"**{theme.rupees(o['amount'])}**")
    return e


def qr_file(o):
    """Your uploaded QR if there is one, else a UPI QR with the exact amount."""
    custom = qr_path(o["guild"])
    if custom.exists():
        return discord.File(custom, filename="qr.png")
    link = "upi://pay?" + urlencode({
        "pa": db.get(o["guild"], "upi"),
        "pn": db.get(o["guild"], "upiname", "Shop"),
        "am": f"{o['amount'] / 100:.2f}",
        "cu": "INR",
        "tn": f"Order {o['id']}",
    })
    buf = io.BytesIO()
    qrcode.make(link).save(buf, format="PNG")
    buf.seek(0)
    return discord.File(buf, filename="qr.png")


async def log(client, guild_id, e):
    channel = client.get_channel(int(db.get(guild_id, "log", 0)))
    if channel:
        try:
            await channel.send(embed=e)
        except discord.HTTPException:
            pass


class OrderButton(discord.ui.DynamicItem[discord.ui.Button],
                  template=r"alter:(?P<action>approve|reject|cancel|yes|no):(?P<oid>\d+)"):
    """Buttons keep working after the bot restarts."""

    LOOK = {
        "approve": ("Approve", "check", discord.ButtonStyle.success),
        "reject": ("Reject", "cross", discord.ButtonStyle.danger),
        "cancel": ("Cancel my order", "trash", discord.ButtonStyle.secondary),
        "yes": ("Yes, received", "money", discord.ButtonStyle.success),
        "no": ("No, not yet", "wait", discord.ButtonStyle.secondary),
    }

    def __init__(self, action, oid):
        label, emoji, style = self.LOOK[action]
        super().__init__(discord.ui.Button(
            label=label, emoji=E(emoji), style=style,
            custom_id=f"alter:{action}:{oid}"))
        self.action, self.oid = action, int(oid)

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], match["oid"])

    async def deny(self, i, text):
        await i.response.send_message(embed=theme.fail(text), ephemeral=True)

    async def callback(self, i: discord.Interaction):
        o = db.order(self.oid)
        if not o:
            return await self.deny(i, "Order not found.")
        owner = await i.client.is_owner(i.user)
        if self.action == "cancel":
            if not (owner or i.user.id == o["buyer"]):
                return await self.deny(i, "This is not your order.")
        elif not owner:
            return await self.deny(i, "Only the shop owner can press this.")
        await getattr(self, "do_" + self.action)(i, o)

    async def close_out(self, i, o, old, new, title):
        if not db.move(o["id"], old, new):
            return await self.deny(i, "This order was already handled.")
        e = order_embed(o, title, theme.RED)
        await i.response.edit_message(embed=e, view=None)
        await log(i.client, o["guild"], e)

    async def do_reject(self, i, o):
        await self.close_out(i, o, "pending", "rejected", f"{E('cross')} Order Rejected")

    async def do_cancel(self, i, o):
        await self.close_out(i, o, "pending", "cancelled", f"{E('trash')} Order Cancelled")

    async def do_approve(self, i, o):
        if not can_take_payment(o["guild"]):
            return await self.deny(i, "Set your UPI ID (`setupi`) or QR (`setqr`) first.")
        if not db.move(o["id"], "pending", "awaiting_payment"):
            return await self.deny(i, "This order was already handled.")
        await i.response.edit_message(
            embed=order_embed(o, f"{E('check')} Order Approved", theme.GREEN), view=None)

        pay = theme.embed(
            f"{E('qr')} Scan & Pay",
            f"Pay exactly **{theme.rupees(o['amount'])}**, "
            "then send your payment screenshot here.", theme.CRIMSON)
        pay.set_image(url="attachment://qr.png")
        await i.followup.send(content=f"<@{o['buyer']}>", embed=pay,
                              file=qr_file(o), allowed_mentions=PING)

        ask = theme.embed(
            f"{E('money')} Payment successful?",
            f"Order **#{o['id']}**: check your bank or UPI app before pressing Yes.",
            theme.GOLD)
        await i.followup.send(content=f"<@{i.user.id}>", embed=ask,
                              view=buttons(o["id"], "yes", "no"), allowed_mentions=PING)

    async def do_yes(self, i, o):
        if not db.move(o["id"], "awaiting_payment", "paid"):
            return await self.deny(i, "This order was already handled.")
        done = order_embed(o, f"{E('crown')} Payment Confirmed", theme.GREEN)
        await i.response.edit_message(content=None, embed=done, view=None)
        await i.followup.send(
            content=f"<@{o['buyer']}> thank you! Your order will be delivered soon. {E('gem')}",
            allowed_mentions=PING)
        await log(i.client, o["guild"], done)
        try:
            buyer = await i.client.fetch_user(o["buyer"])
            await buyer.send(embed=order_embed(o, f"{E('receipt')} Your Receipt", theme.CRIMSON))
        except discord.HTTPException:
            pass  # buyer has DMs closed

    async def do_no(self, i, o):
        if o["status"] != "awaiting_payment":
            return await self.deny(i, "This order was already handled.")
        wait = theme.embed(
            f"{E('wait')} Payment not received yet",
            "Please check your payment and send the screenshot here.", theme.GOLD)
        await i.response.send_message(content=f"<@{o['buyer']}>", embed=wait,
                                      allowed_mentions=PING)


def buttons(oid, *actions):
    view = discord.ui.View(timeout=None)
    for action in actions:
        view.add_item(OrderButton(action, oid))
    return view


async def open_ticket(i, oid):
    """A private channel seen only by the buyer, the owner, admins and the bot."""
    guild = i.guild
    app = await i.client.application_info()
    owner_id = app.team.owner_id if app.team else app.owner.id
    try:
        owner = guild.get_member(owner_id) or await guild.fetch_member(owner_id)
    except discord.NotFound:
        owner = None
    allow = discord.PermissionOverwrite(
        view_channel=True, send_messages=True, attach_files=True,
        embed_links=True, read_message_history=True)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: allow,
        i.user: allow,
    }
    if owner:
        overwrites[owner] = allow
    category = guild.get_channel(int(db.get(guild.id, "category", 0)))
    channel = await guild.create_text_channel(
        f"order-{oid}", category=category, overwrites=overwrites)
    return channel, owner_id


class QuantityModal(discord.ui.Modal):
    def __init__(self, product):
        super().__init__(title="Purchase Details")
        self.product = product
        self.qty = discord.ui.TextInput(
            label="Quantity", max_length=9,
            placeholder=f"{product['min']} to {product['max']}")
        self.add_item(self.qty)

    async def on_submit(self, i: discord.Interaction):
        p = self.product
        text = self.qty.value.strip().replace(",", "")
        qty = int(text) if text.isdecimal() else 0
        if not p["min"] <= qty <= p["max"]:
            return await i.response.send_message(embed=theme.fail(
                f"Enter a number from {p['min']:,} to {p['max']:,}."), ephemeral=True)

        amount = int((Decimal(p["price"]) * qty * 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP))
        if amount < 100:
            return await i.response.send_message(embed=theme.fail(
                "Minimum order value is ₹1. Please increase the quantity."), ephemeral=True)

        await i.response.defer(ephemeral=True, thinking=True)
        if db.one("SELECT 1 FROM orders WHERE guild=? AND buyer=? AND status IN (?,?)",
                  i.guild.id, i.user.id, *db.OPEN):
            return await i.followup.send(embed=theme.fail(
                "You already have an open order. Finish or cancel it first."), ephemeral=True)

        oid = db.run(
            "INSERT INTO orders (guild,buyer,product,qty,amount,status) VALUES (?,?,?,?,?,?)",
            i.guild.id, i.user.id, p["name"], qty, amount, "pending").lastrowid
        try:
            channel, owner_id = await open_ticket(i, oid)
            db.run("UPDATE orders SET channel=? WHERE id=?", channel.id, oid)
            await channel.send(
                content=f"<@{owner_id}> <@{i.user.id}>",
                embed=order_embed(db.order(oid), f"{E('wait')} Waiting for Approval", theme.GOLD),
                view=buttons(oid, "approve", "reject", "cancel"),
                allowed_mentions=PING)
        except discord.HTTPException:
            db.move(oid, "pending", "cancelled")
            return await i.followup.send(embed=theme.fail(
                "I could not open your ticket. The owner should give me "
                "**Manage Channels** and **Manage Roles**."), ephemeral=True)
        await i.followup.send(embed=theme.ok(
            f"Your private ticket is ready: {channel.mention}"), ephemeral=True)


class ShopView(discord.ui.View):
    def __init__(self, guild=None, plain=False):
        super().__init__(timeout=None)
        rows = db.products(guild) if guild else []
        options = [discord.SelectOption(
            label=p["name"], value=str(p["id"]),
            emoji=E("box") if plain or p["emoji"] == "📦" else p["emoji"],
            description=f"₹{p['price']} each • {p['min']:,} to {p['max']:,}")
            for p in rows] or [discord.SelectOption(label="No products", value="0")]
        self.menu = discord.ui.Select(
            custom_id="alter:shop", placeholder="Select a product...", options=options)
        self.menu.callback = self.pick
        self.add_item(self.menu)

    async def pick(self, i: discord.Interaction):
        chosen = i.data["values"][0]
        p = db.one("SELECT * FROM products WHERE id=? AND guild=?", chosen, i.guild.id)
        if not p:
            return await i.response.send_message(embed=theme.fail(
                "That product is gone. Ask the owner to post the shop again."), ephemeral=True)
        await i.response.send_modal(QuantityModal(p))
        try:  # reset the menu so the same product can be picked again
            await i.message.edit(view=ShopView(i.guild.id))
        except discord.HTTPException:
            pass


class Shop(commands.Cog, name="Shop"):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(help="Open the shop menu")
    @commands.guild_only()
    async def shop(self, ctx):
        if not db.products(ctx.guild.id):
            return await ctx.send(embed=theme.fail(
                f"No products yet. Owner: use `{ctx.clean_prefix}addproduct`."))
        e = theme.embed(
            f"{E('crown')} {ctx.guild.name} • AutoBuy",
            f"{theme.LINE}\n"
            f"{E('bolt')} Private ticket for every order\n"
            f"{E('lock')} Owner-verified UPI payment\n"
            f"{E('cross')} No refunds after delivery\n"
            f"{theme.LINE}\n{E('cart')} **Pick a product below**")
        e.set_image(url="attachment://banner.png")

        async def post(plain):
            await ctx.send(embed=e, view=ShopView(ctx.guild.id, plain),
                           file=discord.File(ASSETS / "banner.png", filename="banner.png"))

        try:
            await post(False)
        except discord.HTTPException as error:
            if error.code != 50035:  # not an invalid form (usually a bad emoji)
                raise
            await post(True)

    @commands.command(help="Show your recent orders")
    @commands.guild_only()
    async def myorders(self, ctx):
        rows = db.many("SELECT * FROM orders WHERE guild=? AND buyer=? "
                       "ORDER BY id DESC LIMIT 10", ctx.guild.id, ctx.author.id)
        text = "\n".join(
            f"`#{o['id']}` {o['product']} × {o['qty']:,} • {theme.rupees(o['amount'])} "
            f"• *{o['status'].replace('_', ' ')}*" for o in rows)
        await ctx.send(embed=theme.embed(f"{E('receipt')} Your Orders", text or "No orders yet."))


async def setup(bot):
    bot.add_view(ShopView())
    bot.add_dynamic_items(OrderButton)
    await bot.add_cog(Shop(bot))
