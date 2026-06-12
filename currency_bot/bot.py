"""
Polish Currency Exchange Rate Monitor Bot
Monitors NBP API + popular Polish exchange aggregators for good EUR/USD rates
"""

import asyncio
import logging
import os
from datetime import datetime

import aiohttp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

from config import Config
from scraper import RateScraper
from alert_engine import AlertEngine
from storage import Storage

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log"),
    ],
)
logger = logging.getLogger(__name__)


# ─── Command Handlers ────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    storage = context.bot_data["storage"]
    storage.register_user(chat_id)

    text = (
        "👋 *Witaj w Currency Alert Bot!*\n\n"
        "Monitoruję kursy EUR i USD w polskich kantorach i wysyłam "
        "powiadomienia gdy pojawią się atrakcyjne ceny.\n\n"
        "📋 *Dostępne komendy:*\n"
        "/rates — aktualne kursy z kantorów\n"
        "/thresholds — sprawdź swoje progi alertów\n"
        "/set\\_buy\\_eur <kurs> — ustaw próg kupna EUR (np. `/set_buy_eur 4.20`)\n"
        "/set\\_buy\\_usd <kurs> — ustaw próg kupna USD (np. `/set_buy_usd 3.85`)\n"
        "/set\\_sell\\_eur <kurs> — ustaw próg sprzedaży EUR\n"
        "/set\\_sell\\_usd <kurs> — ustaw próg sprzedaży USD\n"
        "/status — status bota i ostatnie sprawdzenie\n"
        "/help — ta wiadomość\n\n"
        "ℹ️ Bot sprawdza kursy co 15 minut automatycznie."
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def rates(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    scraper: RateScraper = context.bot_data["scraper"]
    msg = await update.message.reply_text("🔄 Pobieram aktualne kursy...")

    try:
        all_rates = await scraper.fetch_all()
        text = scraper.format_rates_message(all_rates)
        await msg.edit_text(text, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error fetching rates: {e}")
        await msg.edit_text("❌ Błąd podczas pobierania kursów. Spróbuj za chwilę.")


async def thresholds(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    storage: Storage = context.bot_data["storage"]
    prefs = storage.get_user_prefs(chat_id)

    lines = ["⚙️ *Twoje progi alertów:*\n"]
    keys = {
        "buy_eur": "Kupno EUR (szukasz taniego EUR) ≤",
        "buy_usd": "Kupno USD (szukasz taniego USD) ≤",
        "sell_eur": "Sprzedaż EUR (szukasz wysokiego kursu skupu) ≥",
        "sell_usd": "Sprzedaż USD (szukasz wysokiego kursu skupu) ≥",
    }
    for key, label in keys.items():
        val = prefs.get(key)
        lines.append(f"• {label} *{val if val else 'nie ustawiono'}*")

    lines.append("\n_Użyj /set\\_buy\\_eur itp. aby zmienić progi._")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def set_threshold(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    storage: Storage = context.bot_data["storage"]
    command = update.message.text.split("@")[0].lstrip("/").split("_", 1)
    # command[0] = "set", command[1] = "buy_eur" etc.
    key = command[1] if len(command) > 1 else ""

    if key not in ("buy_eur", "buy_usd", "sell_eur", "sell_usd"):
        await update.message.reply_text("❌ Nieznana komenda.")
        return

    args = context.args
    if not args:
        await update.message.reply_text(f"Podaj wartość, np. `/{update.message.text.split()[0].lstrip('/')} 4.20`", parse_mode="Markdown")
        return

    try:
        value = float(args[0].replace(",", "."))
    except ValueError:
        await update.message.reply_text("❌ Podaj poprawną liczbę, np. `4.20`", parse_mode="Markdown")
        return

    storage.set_threshold(chat_id, key, value)
    labels = {
        "buy_eur": f"Kupno EUR ≤ {value:.4f} PLN",
        "buy_usd": f"Kupno USD ≤ {value:.4f} PLN",
        "sell_eur": f"Skup EUR ≥ {value:.4f} PLN",
        "sell_usd": f"Skup USD ≥ {value:.4f} PLN",
    }
    await update.message.reply_text(f"✅ Próg ustawiony: *{labels[key]}*", parse_mode="Markdown")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    storage: Storage = context.bot_data["storage"]
    last_check = storage.get_last_check()
    user_count = storage.get_user_count()

    text = (
        "📊 *Status bota:*\n\n"
        f"👥 Użytkownicy: `{user_count}`\n"
        f"🕐 Ostatnie sprawdzenie: `{last_check or 'brak'}`\n"
        f"⏱ Interwał sprawdzania: co `15 minut`\n"
        f"🌐 Źródła: NBP, Kantory.pl, Walutomat"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ─── Periodic Job ─────────────────────────────────────────────────────────────

async def check_rates_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs every 15 minutes: fetch rates, evaluate alerts, notify users."""
    scraper: RateScraper = context.bot_data["scraper"]
    alert_engine: AlertEngine = context.bot_data["alert_engine"]
    storage: Storage = context.bot_data["storage"]

    logger.info("Running scheduled rate check...")
    try:
        all_rates = await scraper.fetch_all()
        storage.save_last_check(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        users = storage.get_all_users()
        for chat_id in users:
            prefs = storage.get_user_prefs(chat_id)
            alerts = alert_engine.evaluate(all_rates, prefs)
            for alert_msg in alerts:
                try:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=alert_msg,
                        parse_mode="Markdown",
                    )
                except Exception as e:
                    logger.warning(f"Could not send alert to {chat_id}: {e}")
    except Exception as e:
        logger.error(f"Error in scheduled check: {e}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable not set!")

    storage = Storage("data.json")
    scraper = RateScraper()
    alert_engine = AlertEngine()

    app = Application.builder().token(token).build()
    app.bot_data["storage"] = storage
    app.bot_data["scraper"] = scraper
    app.bot_data["alert_engine"] = alert_engine

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("rates", rates))
    app.add_handler(CommandHandler("thresholds", thresholds))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("set_buy_eur", set_threshold))
    app.add_handler(CommandHandler("set_buy_usd", set_threshold))
    app.add_handler(CommandHandler("set_sell_eur", set_threshold))
    app.add_handler(CommandHandler("set_sell_usd", set_threshold))

    # Scheduled job every 15 minutes
    app.job_queue.run_repeating(check_rates_job, interval=900, first=10)

    logger.info("Bot started. Polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
