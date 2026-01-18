"""Signal generation for trading predictions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

import pandas as pd


class SignalDirection(Enum):
    """Direction of trading signal."""

    STRONG_BUY = 2
    BUY = 1
    NEUTRAL = 0
    SELL = -1
    STRONG_SELL = -2


class SignalTimeframe(Enum):
    """Timeframe for the signal."""

    SHORT_TERM = "short_term"  # 1-5 days
    MEDIUM_TERM = "medium_term"  # 5-30 days


@dataclass
class Signal:
    """Trading signal data structure."""

    symbol: str
    direction: SignalDirection
    strength: float  # 0.0 to 1.0
    timeframe: SignalTimeframe
    source_agent: str
    indicators: dict[str, Any]
    explanation: str
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert signal to dictionary."""
        return {
            "symbol": self.symbol,
            "direction": self.direction.name.lower(),
            "direction_value": self.direction.value,
            "strength": self.strength,
            "timeframe": self.timeframe.value,
            "source_agent": self.source_agent,
            "indicators": self.indicators,
            "explanation": self.explanation,
            "timestamp": self.timestamp.isoformat(),
        }


class TechnicalSignalGenerator:
    """Generate signals from technical indicators."""

    def generate_signals(self, df: pd.DataFrame, symbol: str) -> list[Signal]:
        """
        Generate trading signals from technical indicators.

        Args:
            df: DataFrame with calculated indicators
            symbol: Stock symbol

        Returns:
            List of generated signals
        """
        if df.empty or len(df) < 2:
            return []

        signals = []
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # Trend signals from moving averages
        signals.extend(self._ma_signals(latest, prev, symbol))

        # RSI signals
        signals.extend(self._rsi_signals(latest, symbol))

        # MACD signals
        signals.extend(self._macd_signals(latest, prev, symbol))

        # Bollinger Band signals
        signals.extend(self._bollinger_signals(latest, symbol))

        # Stochastic signals
        signals.extend(self._stochastic_signals(latest, symbol))

        # ADX trend strength signals
        signals.extend(self._adx_signals(latest, symbol))

        # Price momentum signals
        signals.extend(self._momentum_signals(latest, prev, symbol))

        return signals

    def _ma_signals(
        self, latest: pd.Series, prev: pd.Series, symbol: str
    ) -> list[Signal]:
        """Generate signals from moving average crossovers."""
        signals = []

        # Golden/Death cross (20/50 SMA)
        if all(
            col in latest.index and pd.notna(latest[col]) and pd.notna(prev[col])
            for col in ["sma_20", "sma_50"]
        ):
            sma_20 = latest["sma_20"]
            sma_50 = latest["sma_50"]
            prev_sma_20 = prev["sma_20"]
            prev_sma_50 = prev["sma_50"]

            # Golden cross
            if prev_sma_20 <= prev_sma_50 and sma_20 > sma_50:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.7,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"sma_20": sma_20, "sma_50": sma_50},
                        explanation="Golden cross: 20-day SMA crossed above 50-day SMA",
                    )
                )

            # Death cross
            elif prev_sma_20 >= prev_sma_50 and sma_20 < sma_50:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.7,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"sma_20": sma_20, "sma_50": sma_50},
                        explanation="Death cross: 20-day SMA crossed below 50-day SMA",
                    )
                )

        # Price vs 200 SMA (trend)
        if all(
            col in latest.index and pd.notna(latest[col])
            for col in ["close", "sma_200"]
        ):
            close = latest["close"]
            sma_200 = latest["sma_200"]
            distance = (close - sma_200) / sma_200 * 100

            if distance > 10:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.5,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"close": close, "sma_200": sma_200, "distance_pct": distance},
                        explanation=f"Price {distance:.1f}% above 200-day SMA, strong uptrend",
                    )
                )
            elif distance < -10:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.5,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"close": close, "sma_200": sma_200, "distance_pct": distance},
                        explanation=f"Price {abs(distance):.1f}% below 200-day SMA, strong downtrend",
                    )
                )

        return signals

    def _rsi_signals(self, latest: pd.Series, symbol: str) -> list[Signal]:
        """Generate signals from RSI."""
        signals = []

        if "rsi" in latest.index and pd.notna(latest["rsi"]):
            rsi = latest["rsi"]

            if rsi < 30:
                strength = 0.6 + (30 - rsi) / 100
                oversold_level = "extremely" if rsi < 20 else "significantly" if rsi < 25 else "moderately"
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=min(strength, 0.9),
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"rsi": rsi},
                        explanation=f"RSI at {rsi:.1f} is {oversold_level} oversold (below 30 threshold). "
                                    f"RSI measures momentum on a 0-100 scale. Values below 30 indicate the stock "
                                    f"may be undervalued and due for a bounce as selling pressure exhausts.",
                    )
                )
            elif rsi > 70:
                strength = 0.6 + (rsi - 70) / 100
                overbought_level = "extremely" if rsi > 80 else "significantly" if rsi > 75 else "moderately"
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=min(strength, 0.9),
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"rsi": rsi},
                        explanation=f"RSI at {rsi:.1f} is {overbought_level} overbought (above 70 threshold). "
                                    f"RSI measures momentum on a 0-100 scale. Values above 70 indicate the stock "
                                    f"may be overvalued and due for a pullback as buying pressure exhausts.",
                    )
                )

        return signals

    def _macd_signals(
        self, latest: pd.Series, prev: pd.Series, symbol: str
    ) -> list[Signal]:
        """Generate signals from MACD."""
        signals = []

        if all(
            col in latest.index and pd.notna(latest[col]) and pd.notna(prev[col])
            for col in ["macd", "macd_signal"]
        ):
            macd = latest["macd"]
            signal = latest["macd_signal"]
            prev_macd = prev["macd"]
            prev_signal = prev["macd_signal"]

            histogram = macd - signal

            # MACD bullish crossover
            if prev_macd <= prev_signal and macd > signal:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.65,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"macd": macd, "macd_signal": signal, "histogram": histogram},
                        explanation=f"MACD bullish crossover detected. MACD line ({macd:.3f}) crossed above "
                                    f"signal line ({signal:.3f}). MACD measures the relationship between 12-day "
                                    f"and 26-day EMAs. A bullish crossover suggests increasing upward momentum "
                                    f"and is often a buy signal. Histogram: {histogram:.3f}.",
                    )
                )

            # MACD bearish crossover
            elif prev_macd >= prev_signal and macd < signal:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.65,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"macd": macd, "macd_signal": signal, "histogram": histogram},
                        explanation=f"MACD bearish crossover detected. MACD line ({macd:.3f}) crossed below "
                                    f"signal line ({signal:.3f}). MACD measures the relationship between 12-day "
                                    f"and 26-day EMAs. A bearish crossover suggests increasing downward momentum "
                                    f"and is often a sell signal. Histogram: {histogram:.3f}.",
                    )
                )

        return signals

    def _bollinger_signals(self, latest: pd.Series, symbol: str) -> list[Signal]:
        """Generate signals from Bollinger Bands."""
        signals = []

        if all(
            col in latest.index and pd.notna(latest[col])
            for col in ["close", "bollinger_lower", "bollinger_upper"]
        ):
            close = latest["close"]
            lower = latest["bollinger_lower"]
            upper = latest["bollinger_upper"]

            bb_width = ((upper - lower) / ((upper + lower) / 2)) * 100
            middle = (upper + lower) / 2

            # Price at lower band
            if close <= lower:
                pct_below = ((lower - close) / lower) * 100
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.6,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={
                            "close": close,
                            "bollinger_lower": lower,
                            "bollinger_middle": middle,
                            "bollinger_upper": upper,
                            "bb_width_pct": bb_width,
                        },
                        explanation=f"Price ${close:.2f} is at/below the lower Bollinger Band (${lower:.2f}). "
                                    f"Bollinger Bands show 2 standard deviations from the 20-day moving average (${middle:.2f}). "
                                    f"When price touches the lower band, it often indicates oversold conditions. "
                                    f"Band width is {bb_width:.1f}%, suggesting {'high' if bb_width > 10 else 'moderate' if bb_width > 5 else 'low'} volatility.",
                    )
                )

            # Price at upper band
            elif close >= upper:
                pct_above = ((close - upper) / upper) * 100
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.6,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={
                            "close": close,
                            "bollinger_lower": lower,
                            "bollinger_middle": middle,
                            "bollinger_upper": upper,
                            "bb_width_pct": bb_width,
                        },
                        explanation=f"Price ${close:.2f} is at/above the upper Bollinger Band (${upper:.2f}). "
                                    f"Bollinger Bands show 2 standard deviations from the 20-day moving average (${middle:.2f}). "
                                    f"When price touches the upper band, it often indicates overbought conditions. "
                                    f"Band width is {bb_width:.1f}%, suggesting {'high' if bb_width > 10 else 'moderate' if bb_width > 5 else 'low'} volatility.",
                    )
                )

        return signals

    def _stochastic_signals(self, latest: pd.Series, symbol: str) -> list[Signal]:
        """Generate signals from Stochastic oscillator."""
        signals = []

        if all(
            col in latest.index and pd.notna(latest[col])
            for col in ["stoch_k", "stoch_d"]
        ):
            stoch_k = latest["stoch_k"]
            stoch_d = latest["stoch_d"]

            # Stochastic oversold
            if stoch_k < 20 and stoch_d < 20:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.55,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"stoch_k": stoch_k, "stoch_d": stoch_d},
                        explanation=f"Stochastic K={stoch_k:.1f}, D={stoch_d:.1f} both below 20 (oversold). "
                                    f"The Stochastic oscillator measures momentum on a 0-100 scale. "
                                    f"Values below 20 suggest oversold conditions with potential for reversal.",
                    )
                )

            # Stochastic overbought
            elif stoch_k > 80 and stoch_d > 80:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.55,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={"stoch_k": stoch_k, "stoch_d": stoch_d},
                        explanation=f"Stochastic K={stoch_k:.1f}, D={stoch_d:.1f} both above 80 (overbought). "
                                    f"The Stochastic oscillator measures momentum on a 0-100 scale. "
                                    f"Values above 80 suggest overbought conditions with potential for pullback.",
                    )
                )

        return signals

    def _adx_signals(self, latest: pd.Series, symbol: str) -> list[Signal]:
        """Generate signals from ADX trend strength."""
        signals = []

        if all(
            col in latest.index and pd.notna(latest[col])
            for col in ["adx", "dmp", "dmn"]
        ):
            adx = latest["adx"]
            dmp = latest["dmp"]  # Positive directional movement
            dmn = latest["dmn"]  # Negative directional movement

            # Strong trend with bullish direction
            if adx > 25 and dmp > dmn:
                strength = min(0.7, 0.4 + (adx - 25) / 50)
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=strength,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"adx": adx, "dmp": dmp, "dmn": dmn},
                        explanation=f"ADX at {adx:.1f} indicates {'strong' if adx > 40 else 'moderate'} trend. "
                                    f"Positive DM ({dmp:.1f}) > Negative DM ({dmn:.1f}) confirms bullish direction. "
                                    f"ADX measures trend strength (>25 = trending, >40 = strong trend).",
                    )
                )

            # Strong trend with bearish direction
            elif adx > 25 and dmn > dmp:
                strength = min(0.7, 0.4 + (adx - 25) / 50)
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=strength,
                        timeframe=SignalTimeframe.MEDIUM_TERM,
                        source_agent="technical_analyst",
                        indicators={"adx": adx, "dmp": dmp, "dmn": dmn},
                        explanation=f"ADX at {adx:.1f} indicates {'strong' if adx > 40 else 'moderate'} trend. "
                                    f"Negative DM ({dmn:.1f}) > Positive DM ({dmp:.1f}) confirms bearish direction. "
                                    f"ADX measures trend strength (>25 = trending, >40 = strong trend).",
                    )
                )

        return signals

    def _momentum_signals(self, latest: pd.Series, prev: pd.Series, symbol: str) -> list[Signal]:
        """Generate signals from price momentum vs EMAs."""
        signals = []

        # Price vs short-term EMA momentum
        if all(
            col in latest.index and pd.notna(latest[col])
            for col in ["close", "ema_12", "ema_26"]
        ):
            close = latest["close"]
            ema_12 = latest["ema_12"]
            ema_26 = latest["ema_26"]
            prev_close = prev["close"] if "close" in prev.index and pd.notna(prev["close"]) else close

            # Calculate momentum
            price_vs_ema12 = (close - ema_12) / ema_12 * 100
            ema_spread = (ema_12 - ema_26) / ema_26 * 100
            price_change = (close - prev_close) / prev_close * 100 if prev_close > 0 else 0

            # Strong bullish momentum
            if price_vs_ema12 > 3 and ema_spread > 1 and price_change > 2:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        strength=0.55,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={
                            "close": close,
                            "ema_12": ema_12,
                            "ema_26": ema_26,
                            "price_vs_ema12_pct": price_vs_ema12,
                            "ema_spread_pct": ema_spread,
                        },
                        explanation=f"Strong bullish momentum: Price ${close:.2f} is {price_vs_ema12:.1f}% above 12-day EMA. "
                                    f"EMA-12 is {ema_spread:.1f}% above EMA-26, confirming upward momentum. "
                                    f"Today's move: +{price_change:.1f}%.",
                    )
                )

            # Strong bearish momentum
            elif price_vs_ema12 < -3 and ema_spread < -1 and price_change < -2:
                signals.append(
                    Signal(
                        symbol=symbol,
                        direction=SignalDirection.SELL,
                        strength=0.55,
                        timeframe=SignalTimeframe.SHORT_TERM,
                        source_agent="technical_analyst",
                        indicators={
                            "close": close,
                            "ema_12": ema_12,
                            "ema_26": ema_26,
                            "price_vs_ema12_pct": price_vs_ema12,
                            "ema_spread_pct": ema_spread,
                        },
                        explanation=f"Strong bearish momentum: Price ${close:.2f} is {abs(price_vs_ema12):.1f}% below 12-day EMA. "
                                    f"EMA-12 is {abs(ema_spread):.1f}% below EMA-26, confirming downward momentum. "
                                    f"Today's move: {price_change:.1f}%.",
                    )
                )

        return signals


class SentimentSignalGenerator:
    """Generate signals from sentiment analysis."""

    def generate_signal(
        self,
        symbol: str,
        sentiment: dict,
        source: str = "news",
    ) -> Optional[Signal]:
        """
        Generate a trading signal from sentiment data.

        Args:
            symbol: Stock symbol
            sentiment: Aggregated sentiment dictionary
            source: Source of sentiment (news, social, etc.)

        Returns:
            Signal if sentiment is significant, None otherwise
        """
        if not sentiment:
            return None

        score = sentiment.get("sentiment_score", 0)
        confidence = abs(score)

        # Only generate signal for significant sentiment
        if confidence < 0.2:
            return None

        if score > 0.3:
            direction = SignalDirection.BUY if score > 0.5 else SignalDirection.BUY
            strength = min(0.8, 0.5 + score)
        elif score < -0.3:
            direction = SignalDirection.SELL if score < -0.5 else SignalDirection.SELL
            strength = min(0.8, 0.5 + abs(score))
        else:
            return None

        return Signal(
            symbol=symbol,
            direction=direction,
            strength=strength,
            timeframe=SignalTimeframe.SHORT_TERM,
            source_agent="sentiment_analyst",
            indicators={
                "sentiment_score": score,
                "positive": sentiment.get("average_positive", 0),
                "negative": sentiment.get("average_negative", 0),
                "sample_count": sentiment.get("sample_count", 0),
            },
            explanation=f"Sentiment score: {score:.2f} based on {sentiment.get('sample_count', 0)} samples from {source}",
        )
