# src/data_infrastructure/data_tagging.py

import pandas as pd
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DataTagger:
    def __init__(self):
        logger.info("DataTagger initialized.")

    def _is_bullish_candle(self, open_price, close_price):
        """Determines if a candle is bullish."""
        return close_price > open_price

    def _is_bearish_candle(self, open_price, close_price):
        """Determines if a candle is bearish."""
        return close_price < open_price

    def _is_doji(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Doji."""
        body = abs(close_price - open_price)
        candle_range = high_price - low_price
        if candle_range == 0:
            return False
        return body < (candle_range * 0.1)

    def _is_hammer(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Hammer."""
        body = abs(close_price - open_price)
        lower_shadow = min(open_price, close_price) - low_price
        upper_shadow = high_price - max(open_price, close_price)
        return (lower_shadow > 2 * body) and (upper_shadow < body)

    def _is_inverted_hammer(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is an Inverted Hammer."""
        body = abs(close_price - open_price)
        lower_shadow = min(open_price, close_price) - low_price
        upper_shadow = high_price - max(open_price, close_price)
        return (upper_shadow > 2 * body) and (lower_shadow < body)

    def _is_engulfing_bullish(self, df, i):
        """Determines if a candle is a Bullish Engulfing pattern."""
        if i < 1: return False
        prev_open, prev_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        curr_open, curr_close = df.loc[i, 'open'], df.loc[i, 'close']

        return (prev_close < prev_open and curr_close > curr_open and
                curr_open < prev_close and curr_close > prev_open)

    def _is_engulfing_bearish(self, df, i):
        """Determines if a candle is a Bearish Engulfing pattern."""
        if i < 1: return False
        prev_open, prev_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        curr_open, curr_close = df.loc[i, 'open'], df.loc[i, 'close']

        return (prev_close > prev_open and curr_close < curr_open and
                curr_open > prev_close and curr_close < prev_open)

    def _is_dragonfly_doji(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Dragonfly Doji."""
        return (abs(open_price - close_price) < (high_price - low_price) * 0.05 and
                abs(open_price - high_price) < (high_price - low_price) * 0.05 and
                (min(open_price, close_price) - low_price) > (high_price - low_price) * 0.6)

    def _is_gravestone_doji(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Gravestone Doji."""
        return (abs(open_price - close_price) < (high_price - low_price) * 0.05 and
                abs(open_price - low_price) < (high_price - low_price) * 0.05 and
                (high_price - max(open_price, close_price)) > (high_price - low_price) * 0.6)

    def _is_marubozu_bullish(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Bullish Marubozu."""
        return (close_price > open_price and
                abs(high_price - close_price) < (close_price - open_price) * 0.05 and
                abs(low_price - open_price) < (close_price - open_price) * 0.05)

    def _is_marubozu_bearish(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Bearish Marubozu."""
        return (close_price < open_price and
                abs(high_price - open_price) < (open_price - close_price) * 0.05 and
                abs(low_price - close_price) < (open_price - close_price) * 0.05)

    def _is_spinning_top(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Spinning Top."""
        body = abs(close_price - open_price)
        candle_range = high_price - low_price
        if candle_range == 0: return False
        return (body < (candle_range * 0.2) and
                (high_price - max(open_price, close_price)) > (body * 1.5) and
                (min(open_price, close_price) - low_price) > (body * 1.5))

    def _is_shooting_star(self, open_price, high_price, low_price, close_price):
        """Determines if a candle is a Shooting Star."""
        body = abs(close_price - open_price)
        upper_shadow = high_price - max(open_price, close_price)
        lower_shadow = min(open_price, close_price) - low_price
        return (body < (high_price - low_price) * 0.2 and
                upper_shadow > 2 * body and
                lower_shadow < body)

    def _is_morning_star(self, df, i):
        """Determines if a candle is a Morning Star pattern."""
        if i < 2: return False
        c1_open, c1_close = df.loc[i-2, 'open'], df.loc[i-2, 'close']
        c2_open, c2_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        c3_open, c3_close = df.loc[i, 'open'], df.loc[i, 'close']

        c1_is_bearish = c1_close < c1_open
        c2_is_small_body = abs(c2_close - c2_open) < (df.loc[i-1, 'high'] - df.loc[i-1, 'low']) * 0.2
        c3_is_bullish = c3_close > c3_open

        return (c1_is_bearish and
                c2_is_small_body and
                c2_close < c1_close and
                c3_is_bullish and
                c3_open > c2_close and
                c3_close > c1_open)

    def _is_evening_star(self, df, i):
        """Determines if a candle is an Evening Star pattern."""
        if i < 2: return False
        c1_open, c1_close = df.loc[i-2, 'open'], df.loc[i-2, 'close']
        c2_open, c2_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        c3_open, c3_close = df.loc[i, 'open'], df.loc[i, 'close']

        c1_is_bullish = c1_close > c1_open
        c2_is_small_body = abs(c2_close - c2_open) < (df.loc[i-1, 'high'] - df.loc[i-1, 'low']) * 0.2
        c3_is_bearish = c3_close < c3_open

        return (c1_is_bullish and
                c2_is_small_body and
                c2_close > c1_close and
                c3_is_bearish and
                c3_open < c2_close and
                c3_close < c1_open)

    def _is_three_white_soldiers(self, df, i):
        """Determines if a candle is a Three White Soldiers pattern."""
        if i < 2: return False
        c1_open, c1_close = df.loc[i-2, 'open'], df.loc[i-2, 'close']
        c2_open, c2_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        c3_open, c3_close = df.loc[i, 'open'], df.loc[i, 'close']

        return (c1_close > c1_open and
                c2_close > c2_open and c2_close > c1_close and
                c3_close > c3_open and c3_close > c2_close and
                c2_open > c1_open and
                c3_open > c2_open)

    def _is_three_black_crows(self, df, i):
        """Determines if a candle is a Three Black Crows pattern."""
        if i < 2: return False
        c1_open, c1_close = df.loc[i-2, 'open'], df.loc[i-2, 'close']
        c2_open, c2_close = df.loc[i-1, 'open'], df.loc[i-1, 'close']
        c3_open, c3_close = df.loc[i, 'open'], df.loc[i, 'close']

        return (c1_close < c1_open and
                c2_close < c2_open and c2_close < c1_close and
                c3_close < c3_open and c3_close < c2_close and
                c2_open < c1_open and
                c3_open < c2_open)


    def apply_all_tags(self, df: pd.DataFrame) -> pd.DataFrame:
        """Applies all relevant tags to the OHLCV DataFrame."""
        logger.info("Applying all tags to DataFrame.")

        numeric_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        df.dropna(subset=numeric_cols, inplace=True)

        candlestick_pattern_cols = [
            'is_bullish', 'is_bearish', 'is_doji', 'is_hammer', 'is_inverted_hammer',
            'is_engulfing_bullish', 'is_engulfing_bearish', 'is_dragonfly_doji',
            'is_gravestone_doji', 'is_marubozu_bullish', 'is_marubozu_bearish',
            'is_spinning_top', 'is_shooting_star', 'is_morning_star', 'is_evening_star',
            'is_three_white_soldiers', 'is_three_black_crows'
        ]
        for col in candlestick_pattern_cols:
            df[col] = False

        for i in range(len(df)):
            open_price, high_price, low_price, close_price = df.loc[i, ['open', 'high', 'low', 'close']]

            df.loc[i, 'is_bullish'] = self._is_bullish_candle(open_price, close_price)
            df.loc[i, 'is_bearish'] = self._is_bearish_candle(open_price, close_price)
            df.loc[i, 'is_doji'] = self._is_doji(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_hammer'] = self._is_hammer(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_inverted_hammer'] = self._is_inverted_hammer(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_dragonfly_doji'] = self._is_dragonfly_doji(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_gravestone_doji'] = self._is_gravestone_doji(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_marubozu_bullish'] = self._is_marubozu_bullish(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_marubozu_bearish'] = self._is_marubozu_bearish(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_spinning_top'] = self._is_spinning_top(open_price, high_price, low_price, close_price)
            df.loc[i, 'is_shooting_star'] = self._is_shooting_star(open_price, high_price, low_price, close_price)

            if i >= 1:
                df.loc[i, 'is_engulfing_bullish'] = self._is_engulfing_bullish(df, i)
                df.loc[i, 'is_engulfing_bearish'] = self._is_engulfing_bearish(df, i)
            if i >= 2:
                df.loc[i, 'is_morning_star'] = self._is_morning_star(df, i)
                df.loc[i, 'is_evening_star'] = self._is_evening_star(df, i)
                df.loc[i, 'is_three_white_soldiers'] = self._is_three_white_soldiers(df, i)
                df.loc[i, 'is_three_black_crows'] = self._is_three_black_crows(df, i)

        logger.info("All tags applied.")
        return df

