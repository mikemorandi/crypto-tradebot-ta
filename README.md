# Crypto Swing Trading Bot

A Freqtrade-based swing trading bot for BTC/USDT and ETH/USDT on Binance, using technical analysis indicators (RSI + MACD + Bollinger Bands) for signal generation.

**Target**: 10-15 trades/month with 2:1 risk-reward ratio
**Capital**: Designed for ~1,000 CHF starting capital
**Expected performance**: 15-25% gross annual return

**DISCLAIMER**: Crypto markets are highly volatile. Automated trading can result in total loss of capital. Use at your own risk. Always paper trade first.

## Features

- **Technical Analysis**: RSI, MACD, Bollinger Bands, EMAs
- **Risk Management**: 2% risk per trade, 7% stop-loss, trailing stops, drawdown protection
- **Paper Trading**: Test strategies with simulated capital before going live
- **Telegram Alerts**: Real-time notifications for trades and status
- **Docker Deployment**: Easy setup on any VPS (designed for Hetzner CX22)

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Binance account with API keys (spot trading enabled, withdrawals disabled)
- (Optional) Telegram bot for notifications

### 1. Clone and Configure

```bash
git clone <repo-url>
cd crypto-tradebot-ta

# Create environment file
cp .env.example .env

# Edit .env with your credentials
nano .env
```

### 2. Download Historical Data

```bash
docker-compose run --rm freqtrade download-data \
    --exchange binance \
    --pairs BTC/USDT ETH/USDT \
    --timeframes 1h 4h 1d \
    --days 180
```

### 3. Run Backtest

```bash
docker-compose run --rm freqtrade backtesting \
    --config config.json \
    --strategy SwingStrategy \
    --timeframe 4h \
    --timerange 20240701-
```

### 4. Start Paper Trading

```bash
# Start paper trading (recommended for 3+ months before live)
./scripts/deploy.sh paper

# View logs
docker-compose logs -f freqtrade-paper
```

### 5. Go Live (After Validation)

```bash
# Only after successful paper trading!
./scripts/deploy.sh live
```

## Project Structure

```
.
├── config.json              # Live trading configuration
├── config-paper.json        # Paper trading configuration
├── docker-compose.yml       # Docker services
├── user_data/
│   └── strategies/
│       └── SwingStrategy.py # Main trading strategy
├── scripts/
│   ├── deploy.sh           # Deployment script
│   ├── backup.sh           # Backup script
│   └── health_check.sh     # Health monitoring
└── .env.example            # Environment template
```

## Strategy Overview

### Entry Conditions (all must be true)

1. **Trend**: Price above 50 EMA
2. **Momentum**: RSI recovering from oversold (crossing above 30)
3. **MACD**: Bullish crossover or increasing histogram
4. **Volatility**: Price below Bollinger Band middle
5. **Volume**: Above 20-period average

### Exit Conditions (any triggers exit)

1. **Take Profit**: RSI overbought (>70) + price near upper BB
2. **Trend Reversal**: MACD bearish crossover + price below EMA-20
3. **Stop-Loss**: 7% trailing stop

### Risk Management

| Rule | Value |
|------|-------|
| Risk per trade | 2% of capital |
| Max position size | 20% of capital |
| Hard stop-loss | 7% |
| Trailing stop activation | 3% profit |
| Trailing stop offset | 5% from peak |
| Max drawdown before pause | 10% |

## Configuration

### Binance API Setup

1. Create API key at [Binance](https://www.binance.com/en/my/settings/api-management)
2. Enable: **Read** and **Spot Trading** only
3. **NEVER enable withdrawals**
4. Add IP whitelist for your VPS

### Telegram Setup (Optional)

1. Create bot via [@BotFather](https://t.me/botfather)
2. Get your chat ID via [@userinfobot](https://t.me/userinfobot)
3. Add tokens to `.env`

## Useful Commands

```bash
# View live logs
docker-compose logs -f freqtrade

# Check bot status
docker-compose exec freqtrade freqtrade show-trades

# Run hyperopt (parameter optimization)
docker-compose run --rm freqtrade hyperopt \
    --config config.json \
    --strategy SwingStrategy \
    --hyperopt-loss SharpeHyperOptLoss \
    --epochs 100

# Stop bot
docker-compose stop freqtrade

# Update Freqtrade
docker-compose pull && docker-compose up -d
```

## Monitoring

### Telegram Commands

| Command | Description |
|---------|-------------|
| `/status` | Current open trades |
| `/profit` | Profit/loss summary |
| `/balance` | Current balance |
| `/daily` | Daily profit |
| `/start` / `/stop` | Start/stop bot |

### Health Checks

Add to crontab for automated monitoring:

```bash
# Health check every 5 minutes
*/5 * * * * /path/to/scripts/health_check.sh

# Daily backup at 3 AM
0 3 * * * /path/to/scripts/backup.sh
```

## Performance Targets

| Metric | Target | Warning |
|--------|--------|---------|
| Win rate | >55% | <50% |
| Profit factor | >1.5 | <1.2 |
| Max drawdown | <15% | >15% |
| Trades/month | 10-16 | <5 or >25 |

## Annual Costs (Estimated)

| Item | Cost |
|------|------|
| Hetzner CX22 VPS | ~56 CHF |
| Trading fees | ~60 CHF |
| **Total** | **~116 CHF** |

## License

MIT License - See [LICENSE](LICENSE) for details.
