"""
Swing Trading Strategy for BTC/ETH on 4h timeframe.

Uses RSI + MACD + Bollinger Bands for signal generation.
Target: 10-15 trades/month, 2:1 risk-reward ratio.

Designed for Binance spot trading with 1,000 CHF starting capital.
"""

from freqtrade.strategy import IStrategy, IntParameter, DecimalParameter
from pandas import DataFrame
import pandas_ta as pta
from functools import reduce


class SwingStrategy(IStrategy):
    """
    Swing trading strategy combining multiple technical indicators.

    Entry conditions (all must be true):
    - Price above 50 EMA (trend filter)
    - RSI recovering from oversold (<= 30 -> > 30)
    - MACD bullish crossover or positive histogram momentum
    - Price below Bollinger Band middle band
    - Volume above 20-period average

    Exit conditions (any triggers exit):
    - RSI overbought (> 70) + price near upper BB
    - MACD bearish crossover with price below EMA-20
    """

    INTERFACE_VERSION = 3
    timeframe = '4h'

    # This strategy only goes long (spot trading)
    can_short = False

    # Minimal ROI - let trailing stop handle most exits
    minimal_roi = {
        "0": 0.15,      # 15% take profit immediately available
        "120": 0.10,    # 10% after 20 candles (80 hours)
        "240": 0.05     # 5% after 40 candles (160 hours)
    }

    # Stop-loss configuration
    stoploss = -0.07  # 7% hard stop

    # Trailing stop-loss - locks in profits
    trailing_stop = True
    trailing_stop_positive = 0.03          # Activate after 3% profit
    trailing_stop_positive_offset = 0.05   # Trail at 5% from peak
    trailing_only_offset_is_reached = True

    # Number of candles needed before producing valid signals
    startup_candle_count = 50

    # Order configuration
    order_types = {
        "entry": "limit",
        "exit": "limit",
        "stoploss": "market",
        "stoploss_on_exchange": True
    }

    # Protections against consecutive losses and drawdown
    @property
    def protections(self):
        return [
            {
                "method": "MaxDrawdown",
                "lookback_period_candles": 48,      # 8 days on 4h
                "trade_limit": 4,
                "stop_duration_candles": 12,        # 2 days pause
                "max_allowed_drawdown": 0.10        # 10% max drawdown
            },
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 24,      # 4 days on 4h
                "trade_limit": 2,                   # 2 stop-losses trigger guard
                "stop_duration_candles": 6,         # 1 day pause
                "only_per_pair": False
            }
        ]

    # Hyperoptable parameters for optimization
    rsi_period = IntParameter(10, 20, default=14, space="buy")
    rsi_oversold = IntParameter(25, 35, default=30, space="buy")
    rsi_overbought = IntParameter(65, 75, default=70, space="sell")
    bb_period = IntParameter(15, 25, default=20, space="buy")

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Calculate all technical indicators using pandas-ta."""

        # RSI - Relative Strength Index
        dataframe['rsi'] = pta.rsi(dataframe['close'], length=self.rsi_period.value)

        # MACD - Moving Average Convergence Divergence
        macd = pta.macd(dataframe['close'], fast=12, slow=26, signal=9)
        dataframe['macd'] = macd['MACD_12_26_9']
        dataframe['macdsignal'] = macd['MACDs_12_26_9']
        dataframe['macdhist'] = macd['MACDh_12_26_9']

        # Bollinger Bands
        bbands = pta.bbands(dataframe['close'], length=self.bb_period.value, std=2.0)
        dataframe['bb_upperband'] = bbands[f'BBU_{self.bb_period.value}_2.0']
        dataframe['bb_middleband'] = bbands[f'BBM_{self.bb_period.value}_2.0']
        dataframe['bb_lowerband'] = bbands[f'BBL_{self.bb_period.value}_2.0']

        # EMAs for trend detection
        dataframe['ema_20'] = pta.ema(dataframe['close'], length=20)
        dataframe['ema_50'] = pta.ema(dataframe['close'], length=50)

        # Volume moving average for confirmation
        dataframe['volume_mean'] = dataframe['volume'].rolling(20).mean()

        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Define long entry conditions."""

        conditions = [
            # Trend filter: price above 50 EMA (bullish trend)
            dataframe['close'] > dataframe['ema_50'],

            # Momentum: RSI recovering from oversold
            # Current RSI above threshold AND previous RSI was at or below threshold
            dataframe['rsi'] > self.rsi_oversold.value,
            dataframe['rsi'].shift(1) <= self.rsi_oversold.value,

            # MACD: bullish crossover OR increasing histogram momentum
            (dataframe['macd'] > dataframe['macdsignal']) |
            (dataframe['macdhist'] > dataframe['macdhist'].shift(1)),

            # Volatility: price in lower half of Bollinger Bands
            # Looking for mean reversion opportunities
            dataframe['close'] < dataframe['bb_middleband'],

            # Volume confirmation: above 20-period average
            dataframe['volume'] > dataframe['volume_mean']
        ]

        dataframe.loc[reduce(lambda x, y: x & y, conditions), 'enter_long'] = 1

        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Define exit conditions for long positions."""

        # Take profit: RSI overbought AND price near upper Bollinger Band
        take_profit = (
            (dataframe['rsi'] > self.rsi_overbought.value) &
            (dataframe['close'] > dataframe['bb_upperband'] * 0.98)
        )

        # Trend reversal: MACD bearish crossover with price weakness
        trend_reversal = (
            (dataframe['macd'] < dataframe['macdsignal']) &
            (dataframe['macd'].shift(1) >= dataframe['macdsignal'].shift(1)) &
            (dataframe['close'] < dataframe['ema_20'])
        )

        dataframe.loc[take_profit | trend_reversal, 'exit_long'] = 1

        return dataframe

    def custom_stake_amount(
        self,
        pair: str,
        current_time,
        current_rate: float,
        proposed_stake: float,
        min_stake: float | None,
        max_stake: float,
        leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs
    ) -> float:
        """
        Implement 2% risk-based position sizing.

        Risk management rules:
        - Risk 2% of capital per trade
        - Assume 7% stop-loss distance
        - Cap position at 20% of capital
        """
        # Get available balance in stake currency
        available = self.wallets.get_free(self.config['stake_currency'])

        if available <= 0:
            return 0

        # Risk 2% of available capital per trade
        risk_per_trade = 0.02
        risk_amount = available * risk_per_trade

        # Calculate position size based on stop-loss distance (7%)
        stop_loss_pct = 0.07
        position_size = risk_amount / stop_loss_pct

        # Cap at 20% of capital to avoid over-concentration
        max_position = available * 0.20
        final_stake = min(position_size, max_position)

        # Ensure we meet minimum stake requirements
        if min_stake is not None and final_stake < min_stake:
            return 0

        return min(final_stake, max_stake)
