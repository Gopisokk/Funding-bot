#!/bin/bash
# ═══════════════════════════════════════════════════════
# server_setup.sh — Run this ONCE on the fresh EC2 server
# Usage: bash server_setup.sh
# ═══════════════════════════════════════════════════════

set -e   # exit immediately on any error

echo "━━━ [1/7] Updating system packages ━━━"
sudo apt update && sudo apt upgrade -y

echo "━━━ [2/7] Installing Python, pip, venv, git ━━━"
sudo apt install -y python3 python3-pip python3-venv git

echo "━━━ [3/7] Creating virtual environment ━━━"
cd /home/ubuntu/funding-bot
python3 -m venv venv
source venv/bin/activate

echo "━━━ [4/7] Installing Python dependencies ━━━"
pip install --upgrade pip
pip install -r requirements.txt

echo "━━━ [5/7] Creating backups directory ━━━"
mkdir -p /home/ubuntu/funding-bot/backups

echo "━━━ [6/7] Installing systemd service ━━━"
sudo cp /home/ubuntu/funding-bot/deploy/funding-bot.service /etc/systemd/system/funding-bot.service
sudo systemctl daemon-reload
sudo systemctl enable funding-bot

echo "━━━ [7/7] Setting up daily DB backup cron ━━━"
chmod +x /home/ubuntu/funding-bot/deploy/backup_db.sh
# Add cron job if not already present (0 1 * * * = 06:30 AM IST)
(crontab -l 2>/dev/null | grep -v backup_db; echo "0 1 * * * /home/ubuntu/funding-bot/deploy/backup_db.sh >> /home/ubuntu/funding-bot/backups/backup.log 2>&1") | crontab -

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Setup complete!"
echo ""
echo "  Next step: create your .env file:"
echo "  nano /home/ubuntu/funding-bot/.env"
echo ""
echo "  Then start the bot:"
echo "  sudo systemctl start funding-bot"
echo "  sudo systemctl status funding-bot"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
