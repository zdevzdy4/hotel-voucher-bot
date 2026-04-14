"""
Hotel Booking Confirmation Telegram Bot
Receives free-form text, extracts booking data via AI, generates a PDF confirmation.
Simple polling mode — designed for deployment on Render/Railway/VPS.
"""

import os
import sys
import logging
import tempfile
from datetime import datetime

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

from ai_parser import BookingParser
from pdf_generator import generate_booking_pdf

# ── Configuration ──────────────────────────────────────────────
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

# ── Logging ────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── AI Parser instance ─────────────────────────────────────────
parser = BookingParser(api_key=OPENAI_API_KEY)


# ── Command Handlers ───────────────────────────────────────────

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    welcome_text = (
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
    await update.message.reply_text(welcome_text, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = (
        "📋 *How to use this bot:*\n\n"
        "1️⃣ Send me booking details as a text message\n"
        "2️⃣ I will analyze and extract all information\n"
        "3️⃣ I will generate a PDF Booking Confirmation\n"
        "4️⃣ You receive the PDF document\n\n"
        "*Example message:*\n"
        "```\n"
        "Hotel Sunrise Beach Resort\n"
        "Address: 45 Coastal Road, Antalya\n"
        "Phone: +90 242 555 1234\n"
        "Check-in: May 15, 2026\n"
        "Check-out: May 22, 2026\n"
        "Room: Deluxe Sea View Double\n"
        "Guests: John Smith, Jane Smith\n"
        "Meal: All Inclusive\n"
        "Price: $200/night\n"
        "Total: $1,400\n"
        "```\n\n"
        "You can write in *any language* — I understand Russian, English, "
        "Turkish, Arabic, and many others!\n\n"
        "*Commands:*\n"
        "/start — Welcome message\n"
        "/help — This help message"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


# ── Message Handler ────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming text messages — parse and generate PDF."""
    user = update.effective_user
    text = update.message.text

    if not text or len(text.strip()) < 10:
        await update.message.reply_text(
            "⚠️ Please send more detailed booking information "
            "(hotel name, dates, guests, etc.)"
        )
        return

    logger.info(f"Processing booking request from user {user.id} ({user.first_name})")

    # Send "processing" message
    processing_msg = await update.message.reply_text(
        "⏳ Analyzing your booking information..."
    )

    try:
        # Step 1: Parse text with AI
        booking_data = parser.parse(text)
        logger.info(f"Successfully parsed booking data for hotel: {booking_data.get('hotel_name')}")

        # Update status
        await processing_msg.edit_text(
            "✅ Data extracted! Generating PDF..."
        )

        # Step 2: Generate PDF
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        hotel_short = booking_data.get("hotel_name", "hotel")[:20].replace(" ", "_")
        filename = f"Booking_{hotel_short}_{timestamp}.pdf"

        tmp_dir = tempfile.mkdtemp()
        pdf_path = os.path.join(tmp_dir, filename)

        generate_booking_pdf(booking_data, pdf_path)
        logger.info(f"PDF generated: {pdf_path}")

        # Step 3: Send PDF to user
        with open(pdf_path, "rb") as pdf_file:
            await update.message.reply_document(
                document=pdf_file,
                filename=filename,
                caption=(
                    f"📄 *Booking Confirmation*\n"
                    f"🏨 {booking_data.get('hotel_name', 'Hotel')}\n"
                    f"📅 {booking_data.get('check_in', 'N/A')} — {booking_data.get('check_out', 'N/A')}"
                ),
                parse_mode="Markdown"
            )

        # Delete processing message
        await processing_msg.delete()

        # Clean up temp file
        try:
            os.remove(pdf_path)
            os.rmdir(tmp_dir)
        except OSError:
            pass

    except ValueError as e:
        logger.error(f"Parsing error: {e}")
        await processing_msg.edit_text(
            f"❌ Error analyzing text:\n{str(e)[:200]}\n\n"
            "Please try again with more detailed information."
        )
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        await processing_msg.edit_text(
            "❌ An unexpected error occurred. Please try again.\n"
            "If the problem persists, try rephrasing your booking details."
        )


# ── Error Handler ──────────────────────────────────────────────

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors in the bot."""
    logger.error(f"Exception while handling an update: {context.error}", exc_info=context.error)

    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ An error occurred. Please try again."
            )
        except Exception:
            pass


# ── Main ───────────────────────────────────────────────────────

def main():
    """Start the bot."""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN environment variable is not set!")
        sys.exit(1)

    if not OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY environment variable is not set!")
        sys.exit(1)

    logger.info("Starting Hotel Booking Confirmation Bot...")

    # Build application
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(30)
        .build()
    )

    # Register handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Register error handler
    app.add_error_handler(error_handler)

    # Start polling
    logger.info("Bot is running! Waiting for messages...")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
        poll_interval=1.0,
        timeout=30,
    )


if __name__ == "__main__":
    main()
