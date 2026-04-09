import requests
from dotenv import load_dotenv
import os

load_dotenv()
token = os.getenv("TELEGRAM_TOKEN")

# Check bot is alive
r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10).json()
print("Bot name:    ", r["result"]["first_name"])
print("Bot username:", r["result"]["username"])
print("Bot id:      ", r["result"]["id"])

# Check for recent updates
r2 = requests.get(f"https://api.telegram.org/bot{token}/getUpdates?limit=5", timeout=10).json()
updates = r2.get("result", [])
print(f"\nPending updates in queue: {len(updates)}")
for u in updates:
    msg = u.get("message", {})
    sender = msg.get("from", {}).get("username", "?")
    text   = msg.get("text", "?")
    print(f"  from={sender} text={text}")

print("\nBot is live. Send /start to @fundingintel_bot in Telegram to begin.")
