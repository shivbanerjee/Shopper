"""Look and feel. By Shivam / Alter Devs"""
import discord

from core.emojis import E

BRAND = "✦ By Shivam / Alter Devs ✦"
LINE = "▰▱" * 12

CRIMSON = 0xDC143C
DARK = 0x14060A
GREEN = 0xB3122E  # success stays in the red family
RED = 0x5C0A14
GOLD = 0xFF4D4D


def embed(title, description="", color=CRIMSON):
    e = discord.Embed(title=title, description=description, color=color,
                      timestamp=discord.utils.utcnow())
    e.set_footer(text=BRAND)
    return e


def ok(text):
    return embed(f"{E('check')} Success", text, GREEN)


def fail(text):
    return embed(f"{E('cross')} Oops", text, RED)


def rupees(paise):
    return f"₹{paise / 100:,.2f}"
