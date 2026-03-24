import logging
import datetime
import pytz
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from config import TELEGRAM_TOKEN, CHAT_ID, SCRAPE_INTERVAL_HOURS, MORNING_REPORT_TIME
from database import init_db, save_startup, get_todays_startups, get_yesterdays_startups, backup_to_json
from scraper import fetch_all_feeds
from extractor import process_articles

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

def run_pipeline():
    logging.info("Starting pipeline...")
    articles = fetch_all_feeds()
    logging.info(f"Fetched {len(articles)} potential articles.")
    
    extracted_data = process_articles(articles)
    logging.info(f"Extracted data for {len(extracted_data)} articles.")
    
    saved_count = 0
    for item in extracted_data:
        if save_startup(item['data'], item['source_url']):
            saved_count += 1
            
    logging.info(f"Pipeline finished. Saved {saved_count} new startups.")

def format_report(rows):
    if not rows:
        return "No funding news found."
        
    india_rows = [r for r in rows if r.get('country') == 'India']
    us_rows = [r for r in rows if r.get('country') == 'US']
    
    report_lines = []
    
    for group, name in [(india_rows, "India"), (us_rows, "US")]:
        if not group:
            continue
            
        for r in group:
            import json
            founders = ", ".join(json.loads(r.get('founders', '[]')))
            linkedin_links = json.loads(r.get('linkedin', '[]'))
            company = r.get('company', 'Unknown')
            amount = r.get('amount', 'N/A')
            round_name = r.get('round', '')
            amount_round = f"{amount} | {round_name}" if round_name else amount
            
            search_query = f"{founders} {company} LinkedIn".replace(" ", "+")
            search_link = f"https://google.com/search?q={search_query}"
            
            report_lines.append(f"🏢 {company}")
            report_lines.append(f"💰 {amount_round}")
            if founders:
                report_lines.append(f"👤 Founders: {founders}")
            if r.get('sector'):
                report_lines.append(f"🏭 Sector: {r.get('sector')}")
            if r.get('website'):
                report_lines.append(f"🌐 Website: {r.get('website')}")
            report_lines.append(f"🔍 LinkedIn Search: {search_link}")
            if r.get('source_url'):
                report_lines.append(f"📰 Source: {r.get('source_url')}")
            report_lines.append("─────────────────")
            
    return "\n".join(report_lines)

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot is running! Commands: /summary /yesterday")

async def summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = get_todays_startups()
    report = "📊 Today's Funding News\n\n" + format_report(rows)
    await update.message.reply_text(report, disable_web_page_preview=True)

async def yesterday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = get_yesterdays_startups()
    report = "📊 Yesterday's Funding News\n\n" + format_report(rows)
    await update.message.reply_text(report, disable_web_page_preview=True)

async def backup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    backup_to_json()
    await update.message.reply_text("Backup saved.")

async def scraper_job(context: ContextTypes.DEFAULT_TYPE):
    run_pipeline()

async def morning_report_job(context: ContextTypes.DEFAULT_TYPE):
    yesterday_date = (datetime.datetime.now(pytz.timezone("Asia/Kolkata")) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    rows = get_yesterdays_startups()
    report = f"🌅 Good Morning! Funding Report for {yesterday_date}\n\n" + format_report(rows)
    await context.bot.send_message(chat_id=CHAT_ID, text=report, disable_web_page_preview=True)
    backup_to_json()

if __name__ == '__main__':
    init_db()
    
    # Run pipeline once immediately on startup
    run_pipeline()
    
    if TELEGRAM_TOKEN:
        app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start_cmd))
        app.add_handler(CommandHandler("summary", summary_cmd))
        app.add_handler(CommandHandler("yesterday", yesterday_cmd))
        app.add_handler(CommandHandler("backup", backup_cmd))
        
        # Schedule morning report daily at 06:00 IST
        ist = pytz.timezone("Asia/Kolkata")
        time_parts = MORNING_REPORT_TIME.split(":")
        t = datetime.time(hour=int(time_parts[0]), minute=int(time_parts[1]), tzinfo=ist)
        app.job_queue.run_daily(morning_report_job, time=t)
        
        # Schedule scraper every X hours
        app.job_queue.run_repeating(scraper_job, interval=SCRAPE_INTERVAL_HOURS * 3600, first=SCRAPE_INTERVAL_HOURS * 3600)
        
        logging.info("Bot is polling...")
        app.run_polling()
    else:
        logging.error("TELEGRAM_TOKEN not found in environment!")
