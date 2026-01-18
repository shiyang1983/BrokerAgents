"""Technical indicator calculations using ta library."""

from typing import Optional

import pandas as pd
import structlog

logger = structlog.get_logger()


def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate technical indicators for a DataFrame with OHLCV data.

    Args:
        df: DataFrame with columns: open, high, low, close, volume

    Returns:
        DataFrame with added indicator columns
    """
    try:
        from ta import add_all_ta_features
        from ta.trend import SMAIndicator, EMAIndicator, MACD, ADXIndicator
        from ta.momentum import RSIIndicator, StochasticOscillator, WilliamsRIndicator
        from ta.volatility import BollingerBands, AverageTrueRange
        from ta.volume import OnBalanceVolumeIndicator
    except ImportError:
        logger.error("ta library not installed")
        return df

    if df.empty:
        return df

    # Make a copy to avoid modifying original
    result = df.copy()

    try:
        # Moving Averages
        result["sma_20"] = SMAIndicator(close=result["close"], window=20).sma_indicator()
        result["sma_50"] = SMAIndicator(close=result["close"], window=50).sma_indicator()
        result["sma_200"] = SMAIndicator(close=result["close"], window=200).sma_indicator()
        result["ema_12"] = EMAIndicator(close=result["close"], window=12).ema_indicator()
        result["ema_26"] = EMAIndicator(close=result["close"], window=26).ema_indicator()

        # RSI
        result["rsi"] = RSIIndicator(close=result["close"], window=14).rsi()

        # MACD
        macd = MACD(close=result["close"], window_slow=26, window_fast=12, window_sign=9)
        result["macd"] = macd.macd()
        result["macd_signal"] = macd.macd_signal()
        result["macd_histogram"] = macd.macd_diff()

        # Bollinger Bands
        bb = BollingerBands(close=result["close"], window=20, window_dev=2)
        result["bollinger_lower"] = bb.bollinger_lband()
        result["bollinger_middle"] = bb.bollinger_mavg()
        result["bollinger_upper"] = bb.bollinger_hband()

        # ATR (Average True Range)
        result["atr"] = AverageTrueRange(
            high=result["high"], low=result["low"], close=result["close"], window=14
        ).average_true_range()

        # ADX (Average Directional Index)
        adx = ADXIndicator(
            high=result["high"], low=result["low"], close=result["close"], window=14
        )
        result["adx"] = adx.adx()
        result["dmp"] = adx.adx_pos()  # +DI
        result["dmn"] = adx.adx_neg()  # -DI

        # Stochastic Oscillator
        stoch = StochasticOscillator(
            high=result["high"], low=result["low"], close=result["close"]
        )
        result["stoch_k"] = stoch.stoch()
        result["stoch_d"] = stoch.stoch_signal()

        # Volume indicators
        result["volume_sma"] = SMAIndicator(close=result["volume"].astype(float), window=20).sma_indicator()

        # OBV (On-Balance Volume)
        result["obv"] = OnBalanceVolumeIndicator(
            close=result["close"], volume=result["volume"]
        ).on_balance_volume()

        # Williams %R
        result["willr"] = WilliamsRIndicator(
            high=result["high"], low=result["low"], close=result["close"], lbp=14
        ).williams_r()

    except Exception as e:
        logger.error("Error calculating indicators", error=str(e))

    return result


def get_latest_indicators(df: pd.DataFrame) -> dict:
    """
    Get the latest values for all calculated indicators.

    Args:
        df: DataFrame with indicator columns

    Returns:
        Dictionary of indicator names to values
    """
    if df.empty:
        return {}

    indicator_columns = [
        "sma_20", "sma_50", "sma_200", "ema_12", "ema_26",
        "rsi", "macd", "macd_histogram", "macd_signal",
        "bollinger_lower", "bollinger_middle", "bollinger_upper",
        "atr", "adx", "dmp", "dmn",
        "stoch_k", "stoch_d", "volume_sma", "obv", "willr"
    ]

    latest = {}
    last_row = df.iloc[-1]

    for col in indicator_columns:
        if col in df.columns:
            value = last_row[col]
            if pd.notna(value):
                latest[col] = float(value)

    # Add price data
    for col in ["open", "high", "low", "close", "volume"]:
        if col in df.columns:
            latest[col] = float(last_row[col]) if col != "volume" else int(last_row[col])

    return latest


def detect_trend(df: pd.DataFrame) -> dict:
    """
    Detect current trend based on moving averages.

    Returns:
        Dictionary with trend information
    """
    if df.empty or len(df) < 200:
        return {"trend": "unknown", "strength": 0}

    latest = df.iloc[-1]

    # Check if we have the required indicators
    required = ["close", "sma_20", "sma_50", "sma_200"]
    if not all(col in df.columns and pd.notna(latest[col]) for col in required):
        return {"trend": "unknown", "strength": 0}

    close = latest["close"]
    sma_20 = latest["sma_20"]
    sma_50 = latest["sma_50"]
    sma_200 = latest["sma_200"]

    # Determine trend
    bullish_signals = 0
    bearish_signals = 0

    # Price above/below MAs
    if close > sma_20:
        bullish_signals += 1
    else:
        bearish_signals += 1

    if close > sma_50:
        bullish_signals += 1
    else:
        bearish_signals += 1

    if close > sma_200:
        bullish_signals += 1
    else:
        bearish_signals += 1

    # MA alignment
    if sma_20 > sma_50 > sma_200:
        bullish_signals += 2  # Strong bullish alignment
    elif sma_20 < sma_50 < sma_200:
        bearish_signals += 2  # Strong bearish alignment

    total_signals = bullish_signals + bearish_signals
    if total_signals == 0:
        return {"trend": "neutral", "strength": 0}

    bullish_ratio = bullish_signals / total_signals

    if bullish_ratio > 0.7:
        trend = "bullish"
        strength = bullish_ratio
    elif bullish_ratio < 0.3:
        trend = "bearish"
        strength = 1 - bullish_ratio
    else:
        trend = "neutral"
        strength = 0.5

    return {
        "trend": trend,
        "strength": round(strength, 2),
        "price_vs_sma20": round((close / sma_20 - 1) * 100, 2),
        "price_vs_sma50": round((close / sma_50 - 1) * 100, 2),
        "price_vs_sma200": round((close / sma_200 - 1) * 100, 2),
    }


def detect_momentum(df: pd.DataFrame) -> dict:
    """
    Analyze momentum indicators.

    Returns:
        Dictionary with momentum information
    """
    if df.empty:
        return {"momentum": "unknown"}

    latest = df.iloc[-1]

    result = {"momentum": "neutral", "signals": []}

    # RSI analysis
    if "rsi" in df.columns and pd.notna(latest["rsi"]):
        rsi = latest["rsi"]
        if rsi < 30:
            result["signals"].append({"indicator": "rsi", "signal": "oversold", "value": rsi})
            result["rsi_signal"] = "oversold"
        elif rsi > 70:
            result["signals"].append({"indicator": "rsi", "signal": "overbought", "value": rsi})
            result["rsi_signal"] = "overbought"
        else:
            result["rsi_signal"] = "neutral"
        result["rsi"] = round(rsi, 2)

    # MACD analysis
    if all(col in df.columns for col in ["macd", "macd_signal"]):
        macd = latest["macd"]
        signal = latest["macd_signal"]
        if pd.notna(macd) and pd.notna(signal):
            if macd > signal:
                result["signals"].append({"indicator": "macd", "signal": "bullish", "value": macd - signal})
                result["macd_signal"] = "bullish"
            else:
                result["signals"].append({"indicator": "macd", "signal": "bearish", "value": macd - signal})
                result["macd_signal"] = "bearish"

    # Stochastic analysis
    if all(col in df.columns for col in ["stoch_k", "stoch_d"]):
        stoch_k = latest["stoch_k"]
        stoch_d = latest["stoch_d"]
        if pd.notna(stoch_k) and pd.notna(stoch_d):
            if stoch_k < 20:
                result["signals"].append({"indicator": "stochastic", "signal": "oversold", "value": stoch_k})
            elif stoch_k > 80:
                result["signals"].append({"indicator": "stochastic", "signal": "overbought", "value": stoch_k})

    # Determine overall momentum
    bullish = sum(1 for s in result["signals"] if s["signal"] in ["bullish", "oversold"])
    bearish = sum(1 for s in result["signals"] if s["signal"] in ["bearish", "overbought"])

    if bullish > bearish:
        result["momentum"] = "bullish"
    elif bearish > bullish:
        result["momentum"] = "bearish"
    else:
        result["momentum"] = "neutral"

    return result


def detect_volatility(df: pd.DataFrame) -> dict:
    """
    Analyze volatility indicators.

    Returns:
        Dictionary with volatility information
    """
    if df.empty:
        return {"volatility": "unknown"}

    latest = df.iloc[-1]

    result = {"volatility": "normal"}

    # ATR analysis
    if "atr" in df.columns and pd.notna(latest["atr"]) and "close" in df.columns:
        atr = latest["atr"]
        close = latest["close"]
        atr_percent = (atr / close) * 100

        result["atr"] = round(atr, 2)
        result["atr_percent"] = round(atr_percent, 2)

        if atr_percent > 3:
            result["volatility"] = "high"
        elif atr_percent < 1:
            result["volatility"] = "low"

    # Bollinger Band width
    if all(col in df.columns for col in ["bollinger_upper", "bollinger_lower", "bollinger_middle"]):
        upper = latest["bollinger_upper"]
        lower = latest["bollinger_lower"]
        middle = latest["bollinger_middle"]

        if all(pd.notna(v) for v in [upper, lower, middle]) and middle > 0:
            bb_width = ((upper - lower) / middle) * 100
            result["bb_width"] = round(bb_width, 2)

            # Check if price is near bands
            close = latest.get("close", middle)
            if close >= upper:
                result["bb_position"] = "at_upper"
            elif close <= lower:
                result["bb_position"] = "at_lower"
            else:
                result["bb_position"] = "middle"

    return result
