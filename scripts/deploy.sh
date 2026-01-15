#!/bin/bash
# Deployment script for Freqtrade on Hetzner VPS
# Usage: ./deploy.sh [paper|live]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
MODE="${1:-paper}"

cd "$PROJECT_DIR"

echo "=========================================="
echo "Freqtrade Deployment Script"
echo "Mode: $MODE"
echo "=========================================="

# Check for .env file
if [ ! -f ".env" ]; then
    echo "ERROR: .env file not found!"
    echo "Create .env with the following variables:"
    echo "  BINANCE_API_KEY=your_api_key"
    echo "  BINANCE_API_SECRET=your_api_secret"
    echo "  TELEGRAM_BOT_TOKEN=your_telegram_token (optional)"
    echo "  TELEGRAM_CHAT_ID=your_chat_id (optional)"
    echo "  API_JWT_SECRET=\$(openssl rand -hex 32)"
    echo "  API_WS_TOKEN=\$(openssl rand -hex 32)"
    echo "  API_PASSWORD=your_api_password"
    exit 1
fi

# Load environment variables
source .env

# Pull latest images
echo "[1/5] Pulling latest Docker images..."
docker-compose pull

# Stop existing containers
echo "[2/5] Stopping existing containers..."
docker-compose down --remove-orphans 2>/dev/null || true

# Create necessary directories
echo "[3/5] Ensuring directories exist..."
mkdir -p user_data/data/binance user_data/logs user_data/backtest_results backups

# Download historical data if not present
if [ ! -d "user_data/data/binance" ] || [ -z "$(ls -A user_data/data/binance 2>/dev/null)" ]; then
    echo "[3.5/5] Downloading historical data (this may take a while)..."
    docker-compose run --rm freqtrade download-data \
        --exchange binance \
        --pairs BTC/USDT ETH/USDT \
        --timeframes 1h 4h 1d \
        --days 180
fi

# Start appropriate mode
echo "[4/5] Starting Freqtrade in $MODE mode..."
if [ "$MODE" = "paper" ]; then
    docker-compose --profile paper up -d freqtrade-paper
    CONTAINER="freqtrade-paper"
    PORT="8081"
else
    docker-compose up -d freqtrade
    CONTAINER="freqtrade"
    PORT="8080"
fi

# Wait for startup
echo "[5/5] Waiting for container to start..."
sleep 5

# Verify container is running
if docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
    echo ""
    echo "=========================================="
    echo "Deployment successful!"
    echo "=========================================="
    echo "Container: $CONTAINER"
    echo "API URL: http://127.0.0.1:${PORT}"
    echo ""
    echo "Useful commands:"
    echo "  View logs:     docker-compose logs -f $CONTAINER"
    echo "  Stop bot:      docker-compose stop $CONTAINER"
    echo "  Run backtest:  docker-compose run --rm freqtrade backtesting --config config.json --strategy SwingStrategy"
    echo ""
else
    echo "ERROR: Container failed to start!"
    docker-compose logs "$CONTAINER"
    exit 1
fi
