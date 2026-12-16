"""Red-black custom emojis, uploaded to your bot automatically. By Shivam / Alter Devs"""
import logging
from pathlib import Path

import discord

FOLDER = Path(__file__).resolve().parent.parent / "assets" / "emojis"

# used only if an upload fails
FALLBACK = {
    "check": "✅", "cross": "✖️", "cart": "🛒", "box": "📦", "money": "💰",
    "crown": "👑", "bolt": "⚡", "lock": "🔐", "wait": "⏳", "user": "👤",
    "receipt": "🧾", "qr": "📲", "gear": "🛠️", "book": "📖", "chart": "📊",
    "trash": "🗑️", "gem": "💎",
}
_loaded = {}


def E(name):
    return _loaded.get(name, FALLBACK[name])


async def load(bot):
    """Upload missing emojis to the application, so they work in every server."""
    try:
        have = {e.name: e for e in await bot.fetch_application_emojis()}
    except discord.HTTPException:
        logging.warning("Could not read emojis, using normal ones.")
        return
    for name in FALLBACK:
        key = "ad_" + name
        try:
            emoji = have.get(key) or await bot.create_application_emoji(
                name=key, image=(FOLDER / f"{key}.png").read_bytes())
            _loaded[name] = str(emoji)
        except (discord.HTTPException, OSError) as error:
            logging.warning("Emoji %s not uploaded: %s", key, error)
