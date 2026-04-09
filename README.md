# 🚀 Funding Bot – Startup Intelligence Assistant

An AI-powered Telegram bot that tracks startup funding news (India 🇮🇳 & US 🇺🇸), extracts key insights, and delivers daily reports.

---

## 🎯 Features

* 📡 Collects startup funding news from RSS feeds
* 🧠 Extracts:

  * Company name
  * Funding amount
  * Founder details
  * Contact links
* 🗄️ Stores data using SQLite
* 🤖 Telegram bot interface
* ⏰ Daily report at 6 AM
* 🔍 On-demand queries (`/summary`, `/india`, `/us`)

---

## 🧩 Tech Stack

* Python
* SQLite
* feedparser (RSS)
* BeautifulSoup (scraping)
* Gemini API (AI extraction)
* python-telegram-bot

---

## ⚙️ Setup

```bash
git clone https://github.com/YOUR_USERNAME/Funding-bot.git
cd Funding-bot
pip install -r requirements.txt
```

---

## 🔑 Configuration

Create a `.env` file:

```
TELEGRAM_BOT_TOKEN=your_token
GEMINI_API_KEY=your_key
```

---

## ▶️ Run

```bash
python bot.py
```

---

## 📊 Example Output

```
🚀 Funding Report

🇮🇳 India:
• XYZ AI – $5M
  Founder: Rahul Sharma

🇺🇸 US:
• FinTechPro – $20M
```

---

## 🚀 Future Improvements

* Deduplication system
* Confidence scoring
* Weekly insights
* Personalized filters

---

## 💡 Use Case

Helps developers discover fast-growing startups and reach out for job opportunities.

---

## 📌 Author

Gopi
