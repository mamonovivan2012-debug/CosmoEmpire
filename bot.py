import asyncio
import logging
import os
import random
import sqlite3
from datetime import datetime, date

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = os.getenv("DB_PATH", "game.db")

logging.basicConfig(level=logging.INFO)
bot = Bot(TOKEN)
dp = Dispatcher()

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.row_factory = sqlite3.Row

def db_init():
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS players (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        name TEXT,
        credits INTEGER NOT NULL DEFAULT 500,
        ore INTEGER NOT NULL DEFAULT 100,
        energy INTEGER NOT NULL DEFAULT 100,
        planet_level INTEGER NOT NULL DEFAULT 1,
        fleet_level INTEGER NOT NULL DEFAULT 1,
        wins INTEGER NOT NULL DEFAULT 0,
        losses INTEGER NOT NULL DEFAULT 0,
        last_daily TEXT
    );
    """)
    conn.commit()

def get_player(user_id, username="", name=""):
    p = conn.execute("SELECT * FROM players WHERE user_id=?", (user_id,)).fetchone()
    if not p:
        conn.execute(
            "INSERT INTO players(user_id,username,name) VALUES(?,?,?)",
            (user_id, username, name)
        )
        conn.commit()
        p = conn.execute("SELECT * FROM players WHERE user_id=?", (user_id,)).fetchone()
    return p

def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⛏️ Добыть руду", callback_data="mine"),
         InlineKeyboardButton(text="⚔️ Миссия", callback_data="mission")],
        [InlineKeyboardButton(text="🏗️ Планета", callback_data="planet"),
         InlineKeyboardButton(text="🚀 Флот", callback_data="fleet")],
        [InlineKeyboardButton(text="🎁 Ежедневная награда", callback_data="daily")],
        [InlineKeyboardButton(text="🏆 Рейтинг", callback_data="top"),
         InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton(text="💜 Поддержать проект", callback_data="support")]
    ])

def stats_text(p):
    return (
        f"🪐 <b>{p['name']}</b>\n\n"
        f"💰 Кредиты: <b>{p['credits']}</b>\n"
        f"⛏️ Руда: <b>{p['ore']}</b>\n"
        f"⚡ Энергия: <b>{p['energy']}/100</b>\n"
        f"🪐 Планета: <b>{p['planet_level']}</b> ур.\n"
        f"🚀 Флот: <b>{p['fleet_level']}</b> ур.\n\n"
        f"⚔️ Победы: {p['wins']} | Поражения: {p['losses']}"
    )

@dp.message(CommandStart())
async def start(message: Message):
    p = get_player(message.from_user.id, message.from_user.username or "", message.from_user.full_name)
    await message.answer(
        "🌌 <b>КОСМИЧЕСКАЯ ИМПЕРИЯ</b>\n\n"
        "Ты начинаешь с маленькой планеты. Добывай ресурсы, "
        "улучшай базу, отправляй флот в миссии и поднимайся в рейтинге!\n\n"
        + stats_text(p),
        reply_markup=main_kb()
    )

@dp.callback_query(F.data == "mine")
async def mine(c: CallbackQuery):
    p = get_player(c.from_user.id)
    if p["energy"] < 10:
        await c.answer("⚡ Недостаточно энергии!", show_alert=True)
        return
    amount = random.randint(15, 35) + p["planet_level"] * 4
    conn.execute("UPDATE players SET ore=ore+?, energy=energy-10 WHERE user_id=?", (amount, c.from_user.id))
    conn.commit()
    p = get_player(c.from_user.id)
    await c.message.edit_text(f"⛏️ Ты добыл <b>{amount}</b> руды!\n\n{stats_text(p)}", reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "mission")
async def mission(c: CallbackQuery):
    p = get_player(c.from_user.id)
    if p["energy"] < 20:
        await c.answer("⚡ Нужно хотя бы 20 энергии.", show_alert=True)
        return
    chance = min(90, 50 + p["fleet_level"] * 5)
    if random.randint(1,100) <= chance:
        reward = random.randint(120, 250) + p["fleet_level"] * 30
        conn.execute("UPDATE players SET credits=credits+?, wins=wins+1, energy=energy-20 WHERE user_id=?",
                     (reward, c.from_user.id))
        result = f"🏆 Миссия успешна!\nТы получил <b>{reward}</b> кредитов."
    else:
        conn.execute("UPDATE players SET losses=losses+1, energy=energy-20 WHERE user_id=?",
                     (c.from_user.id,))
        result = "💥 Миссия провалена. Флот вернулся ни с чем."
    conn.commit()
    p = get_player(c.from_user.id)
    await c.message.edit_text(result + "\n\n" + stats_text(p), reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "planet")
async def planet(c: CallbackQuery):
    p = get_player(c.from_user.id)
    cost = 400 * p["planet_level"]
    if p["credits"] < cost:
        text = f"🏗️ Следующее улучшение стоит <b>{cost}</b> кредитов."
    else:
        conn.execute("UPDATE players SET credits=credits-?, planet_level=planet_level+1 WHERE user_id=?",
                     (cost, c.from_user.id))
        conn.commit()
        text = f"🪐 Планета улучшена до <b>{p['planet_level']+1}</b> уровня!"
    p = get_player(c.from_user.id)
    await c.message.edit_text(text + "\n\n" + stats_text(p), reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "fleet")
async def fleet(c: CallbackQuery):
    p = get_player(c.from_user.id)
    cost = 600 * p["fleet_level"]
    if p["credits"] < cost:
        text = f"🚀 Следующее улучшение флота стоит <b>{cost}</b> кредитов."
    else:
        conn.execute("UPDATE players SET credits=credits-?, fleet_level=fleet_level+1 WHERE user_id=?",
                     (cost, c.from_user.id))
        conn.commit()
        text = f"🚀 Флот улучшен до <b>{p['fleet_level']+1}</b> уровня!"
    p = get_player(c.from_user.id)
    await c.message.edit_text(text + "\n\n" + stats_text(p), reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "daily")
async def daily(c: CallbackQuery):
    p = get_player(c.from_user.id)
    today = date.today().isoformat()
    if p["last_daily"] == today:
        await c.answer("🎁 Сегодня ты уже забирал награду!", show_alert=True)
        return
    reward = random.randint(250, 500)
    conn.execute("UPDATE players SET credits=credits+?, energy=100, last_daily=? WHERE user_id=?",
                 (reward, today, c.from_user.id))
    conn.commit()
    p = get_player(c.from_user.id)
    await c.message.edit_text(f"🎁 Ежедневная награда: <b>{reward}</b> кредитов!\n⚡ Энергия восстановлена.\n\n{stats_text(p)}",
                              reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "profile")
async def profile(c: CallbackQuery):
    p = get_player(c.from_user.id)
    await c.message.edit_text("👤 <b>ПРОФИЛЬ КОМАНДИРА</b>\n\n" + stats_text(p), reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "top")
async def top(c: CallbackQuery):
    rows = conn.execute("""
        SELECT name, credits, planet_level, wins
        FROM players
        ORDER BY credits DESC, wins DESC
        LIMIT 10
    """).fetchall()
    text = "🏆 <b>ТОП-10 ИМПЕРИЙ</b>\n\n"
    for i, r in enumerate(rows, 1):
        text += f"{i}. {r['name']} — 💰 {r['credits']} | 🪐 {r['planet_level']} | ⚔️ {r['wins']}\n"
    await c.message.edit_text(text, reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "support")
async def support(c: CallbackQuery):
    await c.message.edit_text(
        "💜 <b>ПОДДЕРЖАТЬ ПРОЕКТ</b>\n\n"
        "Здесь позже можно подключить официальный платёжный механизм Telegram "
        "и продавать косметические предметы или другие разрешённые цифровые товары.\n\n"
        "Пока это информационный экран — платежи не принимаются.",
        reply_markup=main_kb()
    )
    await c.answer()

async def main():
    if not TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN в .env")
    db_init()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
