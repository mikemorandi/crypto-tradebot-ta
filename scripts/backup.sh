#!/bin/bash
# Backup script for Freqtrade trading data
# Run daily via cron: 0 3 * * * /path/to/scripts/backup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_DIR}/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p "$BACKUP_DIR"

echo "[$(date)] Starting backup..."

# Backup database and config files
tar -czf "${BACKUP_DIR}/freqtrade_${DATE}.tar.gz" \
    -C "$PROJECT_DIR" \
    user_data/tradesv3.sqlite \
    user_data/tradesv3.dryrun.sqlite \
    config.json \
    config-paper.json \
    user_data/strategies/ \
    2>/dev/null || true

echo "[$(date)] Backup created: freqtrade_${DATE}.tar.gz"

# Keep only last 30 days of backups
find "$BACKUP_DIR" -name "freqtrade_*.tar.gz" -mtime +30 -delete

echo "[$(date)] Cleaned up old backups (older than 30 days)"
echo "[$(date)] Backup completed successfully"
