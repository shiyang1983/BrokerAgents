"""Prediction aggregation and confidence scoring."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from broker_agents.analysis.prediction.signals import (
    Signal,
    SignalDirection,
    SignalTimeframe,
)


@dataclass
class Prediction:
    """Final prediction data structure."""

    symbol: str
    direction: SignalDirection
    confidence: float
    timeframe: SignalTimeframe
    price_at_prediction: float
    price_target: Optional[float]
    stop_loss: Optional[float]
    supporting_signals: list[Signal]
    risk_level: str  # low, medium, high
    summary: str
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert prediction to dictionary."""
        return {
            "symbol": self.symbol,
            "direction": self.direction.name.lower(),
            "direction_value": self.direction.value,
            "confidence": self.confidence,
            "timeframe": self.timeframe.value,
            "price_at_prediction": self.price_at_prediction,
            "price_target": self.price_target,
            "stop_loss": self.stop_loss,
            "supporting_signals": [s.to_dict() for s in self.supporting_signals],
            "risk_level": self.risk_level,
            "summary": self.summary,
            "timestamp": self.timestamp.isoformat(),
        }


# Default signal weights by agent
DEFAULT_WEIGHTS = {
    "technical_analyst": 0.30,
    "pattern_detector": 0.15,
    "sentiment_analyst": 0.20,
    "market_scanner": 0.10,
    "ipo_tracker": 0.10,
    "news_aggregator": 0.15,
}


class PredictionAggregator:
    """Aggregate signals into final predictions."""

    def __init__(self, weights: Optional[dict[str, float]] = None):
        """
        Initialize the aggregator.

        Args:
            weights: Dictionary of agent name to weight (0-1)
        """
        self.weights = weights or DEFAULT_WEIGHTS

    def aggregate(
        self,
        signals: list[Signal],
        symbol: str,
        current_price: float,
    ) -> Prediction:
        """
        Aggregate multiple signals into a single prediction.

        Args:
            signals: List of signals from various agents
            symbol: Stock symbol
            current_price: Current stock price

        Returns:
            Aggregated prediction
        """
        if not signals:
            return self._neutral_prediction(symbol, current_price)

        # Group signals by timeframe
        short_term = [s for s in signals if s.timeframe == SignalTimeframe.SHORT_TERM]
        medium_term = [s for s in signals if s.timeframe == SignalTimeframe.MEDIUM_TERM]

        # Calculate weighted score
        total_score = 0.0
        total_weight = 0.0

        for signal in signals:
            weight = self.weights.get(signal.source_agent, 0.1)
            score = signal.direction.value * signal.strength * weight
            total_score += score
            total_weight += weight

        if total_weight > 0:
            normalized_score = total_score / total_weight
        else:
            normalized_score = 0.0

        # Map score to direction
        direction = self._score_to_direction(normalized_score)

        # Calculate confidence based on signal agreement
        agreement = self._calculate_agreement(signals)
        confidence = min(0.95, abs(normalized_score) * agreement)

        # Determine timeframe based on signal distribution
        timeframe = (
            SignalTimeframe.SHORT_TERM
            if len(short_term) >= len(medium_term)
            else SignalTimeframe.MEDIUM_TERM
        )

        # Calculate price targets
        price_target, stop_loss = self._calculate_targets(
            current_price, direction, confidence, timeframe
        )

        # Assess risk
        risk_level = self._assess_risk(signals, confidence, normalized_score)

        # Generate summary
        summary = self._generate_summary(
            symbol, direction, signals, confidence, risk_level
        )

        return Prediction(
            symbol=symbol,
            direction=direction,
            confidence=round(confidence, 3),
            timeframe=timeframe,
            price_at_prediction=current_price,
            price_target=price_target,
            stop_loss=stop_loss,
            supporting_signals=signals,
            risk_level=risk_level,
            summary=summary,
        )

    def _neutral_prediction(self, symbol: str, current_price: float) -> Prediction:
        """Create a neutral prediction when no signals available."""
        return Prediction(
            symbol=symbol,
            direction=SignalDirection.NEUTRAL,
            confidence=0.0,
            timeframe=SignalTimeframe.SHORT_TERM,
            price_at_prediction=current_price,
            price_target=None,
            stop_loss=None,
            supporting_signals=[],
            risk_level="low",
            summary=f"No significant signals for {symbol}. Holding neutral position.",
        )

    def _score_to_direction(self, score: float) -> SignalDirection:
        """Map normalized score to signal direction."""
        if score > 0.6:
            return SignalDirection.STRONG_BUY
        elif score > 0.2:
            return SignalDirection.BUY
        elif score < -0.6:
            return SignalDirection.STRONG_SELL
        elif score < -0.2:
            return SignalDirection.SELL
        else:
            return SignalDirection.NEUTRAL

    def _calculate_agreement(self, signals: list[Signal]) -> float:
        """
        Calculate how much signals agree (0.0 to 1.0).

        Higher agreement = higher confidence multiplier.
        """
        if len(signals) < 2:
            return 0.5

        directions = [s.direction.value for s in signals]
        positive = sum(1 for d in directions if d > 0)
        negative = sum(1 for d in directions if d < 0)
        neutral = sum(1 for d in directions if d == 0)

        # Calculate agreement ratio
        max_agreement = max(positive, negative, neutral)
        return max_agreement / len(signals)

    def _calculate_targets(
        self,
        current_price: float,
        direction: SignalDirection,
        confidence: float,
        timeframe: SignalTimeframe,
    ) -> tuple[Optional[float], Optional[float]]:
        """Calculate price target and stop loss."""
        if direction == SignalDirection.NEUTRAL:
            return None, None

        # Base target percentages
        if timeframe == SignalTimeframe.SHORT_TERM:
            target_pct = 0.02 + (confidence * 0.03)  # 2-5%
            stop_pct = 0.01 + (0.02 * (1 - confidence))  # 1-3%
        else:
            target_pct = 0.05 + (confidence * 0.10)  # 5-15%
            stop_pct = 0.03 + (0.05 * (1 - confidence))  # 3-8%

        if direction.value > 0:  # Buy signals
            price_target = round(current_price * (1 + target_pct), 2)
            stop_loss = round(current_price * (1 - stop_pct), 2)
        else:  # Sell signals
            price_target = round(current_price * (1 - target_pct), 2)
            stop_loss = round(current_price * (1 + stop_pct), 2)

        return price_target, stop_loss

    def _assess_risk(
        self,
        signals: list[Signal],
        confidence: float,
        score: float,
    ) -> str:
        """Assess risk level based on signals and confidence."""
        # High confidence with agreement = lower risk
        if confidence > 0.7 and abs(score) > 0.5:
            return "low"

        # Low confidence or conflicting signals = higher risk
        if confidence < 0.3 or abs(score) < 0.2:
            return "high"

        # Check for conflicting signals
        directions = [s.direction.value for s in signals]
        has_buy = any(d > 0 for d in directions)
        has_sell = any(d < 0 for d in directions)

        if has_buy and has_sell:
            return "high"

        return "medium"

    def _generate_summary(
        self,
        symbol: str,
        direction: SignalDirection,
        signals: list[Signal],
        confidence: float,
        risk_level: str,
    ) -> str:
        """Generate human-readable prediction summary."""
        direction_text = {
            SignalDirection.STRONG_BUY: "Strong bullish",
            SignalDirection.BUY: "Bullish",
            SignalDirection.NEUTRAL: "Neutral",
            SignalDirection.SELL: "Bearish",
            SignalDirection.STRONG_SELL: "Strong bearish",
        }

        action_text = {
            SignalDirection.STRONG_BUY: "Consider buying - multiple strong buy signals aligned",
            SignalDirection.BUY: "Leaning bullish - technical indicators suggest upside potential",
            SignalDirection.NEUTRAL: "Hold/Wait - no clear directional signal",
            SignalDirection.SELL: "Leaning bearish - technical indicators suggest downside risk",
            SignalDirection.STRONG_SELL: "Consider selling - multiple strong sell signals aligned",
        }

        # Get signal sources and counts
        source_counts = {}
        for s in signals:
            source = s.source_agent.replace("_", " ").title()
            source_counts[source] = source_counts.get(source, 0) + 1
        sources_text = ", ".join(f"{k} ({v} signal{'s' if v > 1 else ''})"
                                  for k, v in source_counts.items()) if source_counts else "no agents"

        # Count buy vs sell signals
        buy_signals = sum(1 for s in signals if s.direction.value > 0)
        sell_signals = sum(1 for s in signals if s.direction.value < 0)
        neutral_signals = sum(1 for s in signals if s.direction.value == 0)

        # Calculate average signal strength
        avg_strength = sum(s.strength for s in signals) / len(signals) if signals else 0

        # Build detailed summary
        summary_parts = [
            f"## {direction_text[direction]} Outlook for {symbol}",
            f"",
            f"**Confidence:** {confidence*100:.0f}% | **Risk Level:** {risk_level.upper()}",
            f"",
            f"**Recommendation:** {action_text[direction]}",
            f"",
            f"### Signal Analysis",
            f"- Total Signals: {len(signals)} (Buy: {buy_signals}, Sell: {sell_signals}, Neutral: {neutral_signals})",
            f"- Average Signal Strength: {avg_strength*100:.0f}%",
            f"- Sources: {sources_text}",
            f"",
            f"### Key Technical Factors",
        ]

        # Add detailed explanations for each signal
        for i, signal in enumerate(signals, 1):
            strength_desc = "Strong" if signal.strength > 0.7 else "Moderate" if signal.strength > 0.4 else "Weak"
            summary_parts.append(f"")
            summary_parts.append(f"**{i}. {signal.direction.name.replace('_', ' ').title()} Signal ({strength_desc}, {signal.strength*100:.0f}%)**")
            summary_parts.append(f"{signal.explanation}")

        # Add methodology note
        summary_parts.extend([
            f"",
            f"### Methodology",
            f"This prediction aggregates signals from multiple technical indicators using weighted scoring. "
            f"Signal weights: Technical Analysis (30%), Sentiment (20%), Pattern Detection (15%), "
            f"News Analysis (15%), Market Scanning (10%), IPO Tracking (10%). "
            f"Confidence is calculated based on signal agreement and strength.",
        ])

        return "\n".join(summary_parts)


# Singleton instance
_aggregator: Optional[PredictionAggregator] = None


def get_aggregator(weights: Optional[dict[str, float]] = None) -> PredictionAggregator:
    """Get the prediction aggregator instance."""
    global _aggregator
    if _aggregator is None or weights is not None:
        _aggregator = PredictionAggregator(weights)
    return _aggregator
