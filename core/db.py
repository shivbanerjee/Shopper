"""SQLite storage. By Shivam / Alter Devs"""
import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)

con = sqlite3.connect(DATA / "shop.db")
con.row_factory = sqlite3.Row
con.executescript("""
CREATE TABLE IF NOT EXISTS settings (
    guild INTEGER, key TEXT, value TEXT, PRIMARY KEY (guild, key));
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT, guild INTEGER, name TEXT COLLATE NOCASE,
    price TEXT, min INTEGER, max INTEGER, emoji TEXT, UNIQUE (guild, name));
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, guild INTEGER, channel INTEGER,
    buyer INTEGER, product TEXT, qty INTEGER, amount INTEGER,
    status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
""")

OPEN = ("pending", "awaiting_payment")


def run(sql, *args):
    with con:
        return con.execute(sql, args)


def one(sql, *args):
    return con.execute(sql, args).fetchone()


def many(sql, *args):
    return con.execute(sql, args).fetchall()


def get(guild, key, default=None):
    row = one("SELECT value FROM settings WHERE guild=? AND key=?", guild, key)
    return row["value"] if row else default


def put(guild, key, value):
    run("INSERT OR REPLACE INTO settings VALUES (?,?,?)", guild, key, str(value))


def products(guild):
    return many("SELECT * FROM products WHERE guild=? ORDER BY id", guild)


def order(order_id):
    return one("SELECT * FROM orders WHERE id=?", order_id)


def move(order_id, old, new):
    """Change status only if it is still `old`, so a double tap does nothing."""
    return run("UPDATE orders SET status=? WHERE id=? AND status=?",
               new, order_id, old).rowcount == 1
