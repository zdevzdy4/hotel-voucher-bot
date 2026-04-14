"""
Hotel Booking Confirmation Telegram Bot — Custom Polling Runner
Uses raw requests with forced TLS 1.2 to work in restricted environments.
"""

import os
import sys
import ssl
import json
import time
import logging
import tempfile
import traceback
from datetime import datetime
from urllib3.util.ssl_ import create_urllib3_context

import requests
from requests.adapters import HTTPAdapter
from urllib3.poolmanager import PoolManager

from ai_parser import BookingParser
from pdf_generator import generate_booking_pdf

# ── Force TLS 1.2 adapter ─────────────────────────────────────
class TLS12Adapter(HTTPAdapter):
    """Force TLS 1.2 for all connections."""
    def init_poolmanager(self, *args, **kwargs):
        ctx = create_urllib3_context()
        ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)

# ── Configuration ──────────────────────────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8192391768:AAE79iR2NTdo08XWrFXpn-dcgKenMM3PCss")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# ── Logging ────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("bot")

# ── HTTP session with TLS 1.2 ─────────────────────────────────
session = requests.Session()
session.mount("https://", TLS12Adapter())

# ── AI Parser ──────────────────────────────────────────────────
parser = BookingParser(api_key=OPENAI_API_KEY)


# ── Telegram API helpers ───────────────────────────────────────

def tg(method, **kwargs):
    """Call Telegram Bot API."""
    for attempt in range(3):
        try:
            r = session.post(f"{API}/{method}", json=kwargs, timeout=60)
            data = r.json()
            if not data.get("ok"):
                log.warning(f"TG {method} not ok: {data}")
            return data
        except Exception as e:
            log.warning(f"TG {method} attempt {attempt+1} failed: {e}")
            time.sleep(2)
    return {}


def tg_file(method, file_path, filename, **params):
    """Send a file via Telegram API."""
    for attempt in range(3):
        try:
            with open(file_path, "rb") as f:
                r = session.post(
                    f"{API}/{method}",
                    data=params,
                    files={"document": (filename, f, "application/pdf")},
                    timeout=120,
                )
            return r.json()
        except Exception as e:
            log.warning(f"TG file send attempt {attempt+1} failed: {e}")
            time.sleep(2)
    return {}


def send(chat_id, text, parse_mode="Markdown"):
    return tg("sendMessage", chat_id=chat_id, text=text, parse_mode=parse_mode)


def edit(chat_id, msg_id, text):
    return tg("editMessageText", chat_id=chat_id, message_id=msg_id, text=text)


def delete(chat_id, msg_id):
    return tg("deleteMessage", chat_id=chat_id, message_id=msg_id)


def send_doc(chat_id, path, name, caption=""):
    return tg_file("sendDocument", path, name,
                   chat_id=str(chat_id), caption=caption, parse_mode="Markdown")


# ── Bot handlers ───────────────────────────────────────────────

WELCOME = (
    "🏨 *Hotel Booking Confirmation Generator*\n\n"
    "Welcome! I can generate professional PDF booking confirmations.\n\n"
    "*How to use:*\n"
    "Simply send me the booking details in any format and any language. "
    "I will analyze the text, extract all information, and generate "
    "a beautiful PDF confirmation document.\n\n"
    "*Information I can extract:*\n"
    "• Hotel name, address, contacts\n"
    "• Check-in / Check-out dates\n"
    "• Room types and categories\n"
    "• Guest names and passport details\n"
    "• Meal plans (AI, HB, BB, FB, etc.)\n"
    "• Prices and total cost\n"
    "• Special requests and notes\n"
    "• Any additional information\n\n"
    "📝 Just paste your booking info and I'll do the rest!"
)

HELP = (
    "📋 *How to use this bot:*\n\n"
    "1️⃣ Send me booking details as a text message\n"
    "2️⃣ I will analyze and extract all information\n"
    "3️⃣ I will generate a PDF Booking Confirmation\n"
    "4️⃣ You receive the PDF document\n\n"
    "You can write in *any language* — I understand Russian, English, "
    "Turkish, Arabic, and many others!\n\n"
    "*Commands:*\n"
    "/start — Welcome message\n"
    "/help — This help message"
)


def handle_start(chat_id):
    send(chat_id, WELCOME)


def handle_help(chat_id):
    send(chat_id, HELP)


def handle_text(chat_id, text):
    if len(text.strip()) < 10:
        send(chat_id, "⚠️ Please send more detailed booking information (hotel name, dates, guests, etc.)", parse_mode=None)
        return

    r = send(chat_id, "⏳ Analyzing your booking information...")
    msg_id = r.get("result", {}).get("message_id")

    try:
        # Parse with AI
        booking = parser.parse(text)
        log.info(f"Parsed: {booking.get('hotel_name')}")

        if msg_id:
            edit(chat_id, msg_id, "✅ Data extracted! Generating PDF...")

        # Generate PDF
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        hotel_short = booking.get("hotel_name", "hotel")[:20].replace(" ", "_")
        fname = f"Booking_{hotel_short}_{ts}.pdf"
        tmp = tempfile.mkdtemp()
        pdf_path = os.path.join(tmp, fname)

        generate_booking_pdf(booking, pdf_path)
        log.info(f"PDF: {pdf_path}")

        # Send PDF
        caption = (
            f"📄 *Booking Confirmation*\n"
            f"🏨 {booking.get('hotel_name', 'Hotel')}\n"
            f"📅 {booking.get('check_in', 'N/A')} — {booking.get('check_out', 'N/A')}"
        )
        send_doc(chat_id, pdf_path, fname, caption)

        if msg_id:
            delete(chat_id, msg_id)

        try:
            os.remove(pdf_path)
            os.rmdir(tmp)
        except OSError:
            pass

    except Exception as e:
        log.error(f"Error: {e}\n{traceback.format_exc()}")
        if msg_id:
            edit(chat_id, msg_id,
                 f"Error: {str(e)[:200]}\n\nPlease try again with more detailed information.")
        else:
            send(chat_id, f"Error: {str(e)[:200]}\n\nPlease try again.")


def process_update(update):
    """Process a single Telegram update."""
    msg = update.get("message", {})
    if not msg:
        return

    chat_id = msg.get("chat", {}).get("id")
    text = msg.get("text", "")
    if not chat_id or not text:
        return

    log.info(f"Message from {chat_id}: {text[:80]}")

    if text.startswith("/start"):
        handle_start(chat_id)
    elif text.startswith("/help"):
        handle_help(chat_id)
    elif text.startswith("/"):
        send(chat_id, "Unknown command. Use /start or /help.", parse_mode=None)
    else:
        handle_text(chat_id, text)


# ── Main polling loop ─────────────────────────────────────────

def main():
    log.info("Starting Hotel Booking Confirmation Bot...")

    # Delete any webhook first
    tg("deleteWebhook", drop_pending_updates=True)
    log.info("Webhook deleted, starting polling...")

    me = tg("getMe")
    log.info(f"Bot: @{me.get('result', {}).get('username', '?')}")

    offset = 0
    consecutive_errors = 0

    while True:
        try:
            r = session.post(
                f"{API}/getUpdates",
                json={"offset": offset, "timeout": 30, "allowed_updates": ["message"]},
                timeout=60,
            )
            data = r.json()

            if not data.get("ok"):
                log.warning(f"getUpdates not ok: {data}")
                time.sleep(5)
                consecutive_errors += 1
                if consecutive_errors > 10:
                    log.error("Too many consecutive errors, restarting...")
                    time.sleep(30)
                    consecutive_errors = 0
                continue

            consecutive_errors = 0
            updates = data.get("result", [])

            for upd in updates:
                offset = upd["update_id"] + 1
                try:
                    process_update(upd)
                except Exception as e:
                    log.error(f"Error processing update: {e}\n{traceback.format_exc()}")

        except requests.exceptions.Timeout:
            # Normal for long polling
            continue
        except Exception as e:
            log.error(f"Polling error: {e}")
            time.sleep(5)
            consecutive_errors += 1


if __name__ == "__main__":
    main()
