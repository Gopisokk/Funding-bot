#!/bin/bash
# Daily SQLite backup — scheduled via cron at 1:00 AM UTC (6:30 AM IST)
BACKUP_DIR="/home/ubuntu/funding-bot/backups"
DB_PATH="/home/ubuntu/funding-bot/startups.db"
DATE=$(date +%Y%m%d)
BACKUP_FILE="$BACKUP_DIR/startups_$DATE.db"

mkdir -p "$BACKUP_DIR"

if [ -f "$DB_PATH" ]; then
    cp "$DB_PATH" "$BACKUP_FILE"
    echo "[$(date)] Backup saved: $BACKUP_FILE ($(du -sh $BACKUP_FILE | cut -f1))"
    # Keep only last 7 daily backups to save disk space
    ls -t "$BACKUP_DIR"/startups_*.db | tail -n +8 | xargs -r rm --
    echo "[$(date)] Old backups pruned. Total backups: $(ls $BACKUP_DIR/startups_*.db | wc -l)"
else
    echo "[$(date)] ERROR: DB file not found at $DB_PATH"
fi
