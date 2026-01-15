#!/bin/bash
# Health check script for Freqtrade
# Run via cron: */5 * * * * /path/to/scripts/health_check.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
CONTAINER="freqtrade"

# Load environment variables if .env exists
if [ -f "${PROJECT_DIR}/.env" ]; then
    source "${PROJECT_DIR}/.env"
fi

send_telegram_alert() {
    local message="$1"
    if [ -n "$TELEGRAM_BOT_TOKEN" ] && [ -n "$TELEGRAM_CHAT_ID" ]; then
        curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
            -d "chat_id=${TELEGRAM_CHAT_ID}" \
            -d "text=${message}" \
            -d "parse_mode=HTML" > /dev/null 2>&1
    fi
}

# Check if container is running
if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
    MESSAGE="Freqtrade container is not running! Attempting restart..."
    echo "[$(date)] ERROR: $MESSAGE"
    send_telegram_alert "$MESSAGE"

    # Attempt restart
    cd "$PROJECT_DIR" && docker-compose up -d freqtrade

    sleep 10

    if docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
        send_telegram_alert "Freqtrade container restarted successfully"
        echo "[$(date)] Container restarted successfully"
    else
        send_telegram_alert "CRITICAL: Freqtrade container failed to restart!"
        echo "[$(date)] CRITICAL: Container failed to restart"
        exit 1
    fi
fi

# Check for errors in recent logs
RECENT_ERRORS=$(docker logs --tail 50 "$CONTAINER" 2>&1 | grep -i "error\|exception\|critical" | tail -5)
if [ -n "$RECENT_ERRORS" ]; then
    echo "[$(date)] WARNING: Recent errors detected in logs"
    echo "$RECENT_ERRORS"
fi

# Check API health (if enabled)
API_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:8080/api/v1/ping" 2>/dev/null || echo "000")
if [ "$API_RESPONSE" != "200" ]; then
    echo "[$(date)] WARNING: API not responding (HTTP $API_RESPONSE)"
fi

echo "[$(date)] Health check completed"
