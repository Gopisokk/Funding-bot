import logging
import json
import datetime
import pytz
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

from config import (
    TELEGRAM_TOKEN, CHAT_ID,
    SCRAPE_INTERVAL_HOURS, MORNING_REPORT_TIME,
)
from database import (
    init_db, backup_to_json,
    get_todays_startups, get_yesterdays_startups,
    search_startups, get_stats,
)
from scraper import fetch_all_feeds
from extractor import process_raw_articles
from sec_edgar import fetch_sec_edgar

logging.basicConfig(
    format  = "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level   = logging.INFO,
)
logger = logging.getLogger(__name__)

IST = pytz.timezone("Asia/Kolkata")

# ─────────────────────────────────────────────
# PIPELINE
# ─────────────────────────────────────────────

def run_pipeline():
    """
    Full data pipeline:
      1. RSS feeds    → raw_articles
      2. SEC EDGAR    → raw_articles (source="sec_edgar")
      3. Extractor    → reads raw_articles → startups table
    """
    logger.info("═══════ Pipeline start ═══════")

    # Step 1: RSS
    rss_new, rss_dup = fetch_all_feeds()
    logger.info(f"RSS: {rss_new} new articles, {rss_dup} already seen")

    # Step 2: SEC EDGAR
    sec_new, sec_dup = fetch_sec_edgar()
    logger.info(f"SEC EDGAR: {sec_new} new filings, {sec_dup} already seen")

    # Step 3: Extract
    counters = process_raw_articles()
    logger.info(
        f"Extraction: saved={counters['saved']} | "
        f"skipped_keywords={counters['skipped_keywords']} | "
        f"groq_errors={counters['groq_errors']} | "
        f"validation_fails={counters['validation_fails']} | "
        f"duplicates={counters['duplicates']}"
    )

    logger.info("═══════ Pipeline done  ═══════")
    return counters


# ─────────────────────────────────────────────
# MESSAGE FORMATTING
# ─────────────────────────────────────────────

def format_report(rows: list) -> list[str]:
    """
    Format startup rows into a list of message chunks (≤4096 chars each).
    Telegram has a 4096-char per-message limit.
    """
    if not rows:
        return ["No funding news found."]

    india_rows = [r for r in rows if r.get("country") == "India"]
    us_rows    = [r for r in rows if r.get("country") == "US"]

    lines = []

    for group, label in [(india_rows, "🇮🇳 India"), (us_rows, "🇺🇸 US")]:
        if not group:
            continue
        lines.append(f"\n━━━ {label} ━━━")
        for r in group:
            founders       = ", ".join(json.loads(r.get("founders", "[]") or "[]"))
            linkedin_links = json.loads(r.get("linkedin", "[]") or "[]")
            company        = r.get("company") or "Unknown"
            amount         = r.get("amount") or "N/A"
            round_name     = r.get("round") or ""
            amount_str     = f"{amount} | {round_name}" if round_name else amount
            verified_tag   = " ✅" if r.get("verified") else ""

            search_q    = f"{founders} {company} LinkedIn".replace(" ", "+")
            search_link = f"https://google.com/search?q={search_q}"

            lines.append(f"🏢 {company}{verified_tag}")
            lines.append(f"💰 {amount_str}")
            if founders:
                lines.append(f"👤 {founders}")
            if r.get("sector"):
                lines.append(f"🏭 {r['sector']}")
            if r.get("website"):
                lines.append(f"🌐 {r['website']}")
            if linkedin_links:
                lines.append(f"🔗 {linkedin_links[0]}")
            else:
                lines.append(f"🔍 {search_link}")
            if r.get("source_url"):
                lines.append(f"📰 {r['source_url']}")
            lines.append("─" * 20)

    # Chunk into <=4096 char messages
    chunks   = []
    current  = ""
    for line in lines:
        addition = line + "\n"
        if len(current) + len(addition) > 4000:
            chunks.append(current.strip())
            current = addition
        else:
            current += addition
    if current.strip():
        chunks.append(current.strip())

    return chunks if chunks else ["No data to display."]


async def send_chunks(target, chunks: list[str], **kwargs):
    """Send a list of message chunks to a chat."""
    for chunk in chunks:
        await target.reply_text(chunk, disable_web_page_preview=True, **kwargs)


# ─────────────────────────────────────────────
# TELEGRAM COMMANDS
# ─────────────────────────────────────────────

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🤖 *Startup Funding Bot*\n\n"
        "Commands:\n"
        "/summary — today's funding news\n"
        "/yesterday — yesterday's funding news\n"
        "/india — today's India deals only\n"
        "/us — today's US deals only\n"
        "/search <query> — search all startups\n"
        "/status — pipeline stats & health\n"
        "/refresh — run pipeline now\n"
        "/backup — export DB to JSON\n"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows   = get_todays_startups()
    header = f"📊 *Today's Funding News* ({len(rows)} deals)\n"
    await update.message.reply_text(header, parse_mode="Markdown")
    for chunk in format_report(rows):
        await update.message.reply_text(chunk, disable_web_page_preview=True)


async def yesterday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows   = get_yesterdays_startups()
    header = f"📊 *Yesterday's Funding News* ({len(rows)} deals)\n"
    await update.message.reply_text(header, parse_mode="Markdown")
    for chunk in format_report(rows):
        await update.message.reply_text(chunk, disable_web_page_preview=True)


async def india_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = [r for r in get_todays_startups() if r.get("country") == "India"]
    await update.message.reply_text(f"🇮🇳 *India Today* ({len(rows)} deals)", parse_mode="Markdown")
    for chunk in format_report(rows):
        await update.message.reply_text(chunk, disable_web_page_preview=True)


async def us_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = [r for r in get_todays_startups() if r.get("country") == "US"]
    await update.message.reply_text(f"🇺🇸 *US Today* ({len(rows)} deals)", parse_mode="Markdown")
    for chunk in format_report(rows):
        await update.message.reply_text(chunk, disable_web_page_preview=True)


async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args).strip()
    if not query:
        await update.message.reply_text("Usage: /search <company or sector name>")
        return
    rows = search_startups(query)
    if not rows:
        await update.message.reply_text(f"No results for: {query}")
        return
    await update.message.reply_text(f"🔎 *Results for \"{query}\"* ({len(rows)} found)", parse_mode="Markdown")
    for chunk in format_report(rows):
        await update.message.reply_text(chunk, disable_web_page_preview=True)


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    stats = get_stats()

    skip_lines = "\n".join(
        f"  • {reason}: {cnt}"
        for reason, cnt in (stats.get("top_skip_reasons") or [])
    ) or "  (none)"

    text = (
        f"📡 *Bot Status*\n\n"
        f"*Pipeline Queue*\n"
        f"  Pending articles: {stats['pending']}\n"
        f"  Retry queue:      {stats['retry_queue']}\n"
        f"  Processed total:  {stats['processed_total']}\n\n"
        f"*Startups DB*\n"
        f"  Today:  {stats['startups_today']}\n"
        f"  Total:  {stats['startups_total']}\n\n"
        f"*Top Skip Reasons*\n{skip_lines}"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def refresh_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔄 Running pipeline now...")
    counters = run_pipeline()
    await update.message.reply_text(
        f"✅ *Pipeline complete*\n\n"
        f"Saved: {counters['saved']} new startups\n"
        f"Groq errors: {counters['groq_errors']}\n"
        f"Duplicates skipped: {counters['duplicates']}",
        parse_mode="Markdown"
    )


async def backup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    backup_to_json()
    await update.message.reply_text("✅ Backup saved to backup.json")


# ─────────────────────────────────────────────
# SCHEDULED JOBS
# ─────────────────────────────────────────────

async def scraper_job(context: ContextTypes.DEFAULT_TYPE):
    run_pipeline()


async def morning_report_job(context: ContextTypes.DEFAULT_TYPE):
    yesterday = (
        datetime.datetime.now(IST) - datetime.timedelta(days=1)
    ).strftime("%Y-%m-%d")
    rows   = get_yesterdays_startups()
    header = f"🌅 *Good Morning! Funding Report for {yesterday}*\n({len(rows)} deals)\n"
    await context.bot.send_message(
        chat_id     = CHAT_ID,
        text        = header,
        parse_mode  = "Markdown",
    )
    for chunk in format_report(rows):
        await context.bot.send_message(
            chat_id              = CHAT_ID,
            text                 = chunk,
            disable_web_page_preview = True,
        )
    backup_to_json()


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    init_db()

    # Run pipeline immediately on startup
    run_pipeline()

    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN not set in .env — bot cannot start.")
        raise SystemExit(1)

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start",     start_cmd))
    app.add_handler(CommandHandler("summary",   summary_cmd))
    app.add_handler(CommandHandler("yesterday", yesterday_cmd))
    app.add_handler(CommandHandler("india",     india_cmd))
    app.add_handler(CommandHandler("us",        us_cmd))
    app.add_handler(CommandHandler("search",    search_cmd))
    app.add_handler(CommandHandler("status",    status_cmd))
    app.add_handler(CommandHandler("refresh",   refresh_cmd))
    app.add_handler(CommandHandler("backup",    backup_cmd))

    # Scheduled jobs
    ist = pytz.timezone("Asia/Kolkata")
    hour, minute = map(int, MORNING_REPORT_TIME.split(":"))
    morning_time = datetime.time(hour=hour, minute=minute, tzinfo=ist)

    app.job_queue.run_daily(morning_report_job, time=morning_time)
    app.job_queue.run_repeating(
        scraper_job,
        interval = SCRAPE_INTERVAL_HOURS * 3600,
        first    = SCRAPE_INTERVAL_HOURS * 3600,
    )

    logger.info("Bot is polling. Send /start to your bot to begin.")
    app.run_polling()
