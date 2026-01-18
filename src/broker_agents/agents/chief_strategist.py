"""Chief Strategist Agent - Orchestrates all agents and generates final predictions."""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

import structlog

from broker_agents.analysis.prediction.aggregator import (
    Prediction,
    PredictionAggregator,
    get_aggregator,
)
from broker_agents.analysis.prediction.signals import Signal, SignalDirection, SignalTimeframe
from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import Event, EventBus, EventType
from broker_agents.data.sources.yfinance_source import get_yfinance_source

logger = structlog.get_logger()


class ChiefStrategistAgent(BaseAgent):
    """Orchestrator agent that aggregates signals and generates predictions."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float = 60.0,  # Run every 1 minute
    ):
        super().__init__(
            name="chief_strategist",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds,
        )
        self.data_source = get_yfinance_source()
        self.aggregator = get_aggregator()

        # Signal storage (grouped by symbol)
        self._signals: dict[str, list[Signal]] = defaultdict(list)
        self._signal_expiry = timedelta(hours=2)  # Keep signals for 2 hours

        # Store latest predictions with timestamps
        self._predictions: dict[str, Prediction] = {}
        self._prediction_expiry = timedelta(hours=4)  # Keep predictions for 4 hours

        # Track agent health
        self._agent_heartbeats: dict[str, datetime] = {}

    def get_subscribed_events(self) -> list[EventType]:
        """Subscribe to all signal and status events."""
        return [
            EventType.SIGNAL_GENERATED,
            EventType.TECHNICAL_SIGNAL,
            EventType.SENTIMENT_SCORE,
            EventType.PATTERN_DETECTED,
            EventType.TOP_MOVERS_DETECTED,
            EventType.IPO_PERFORMANCE_UPDATE,
            EventType.AGENT_HEARTBEAT,
            EventType.AGENT_STARTED,
            EventType.AGENT_STOPPED,
        ]

    async def handle_event(self, event: Event) -> None:
        """Handle incoming signals and events."""
        if event.event_type == EventType.SIGNAL_GENERATED:
            await self._process_signal(event.payload)

        elif event.event_type == EventType.TECHNICAL_SIGNAL:
            # Extract signals from technical analysis
            signals = event.payload.get("signals", [])
            for signal_data in signals:
                await self._process_signal(signal_data)

        elif event.event_type == EventType.SENTIMENT_SCORE:
            # Convert sentiment to signal if significant
            await self._process_sentiment(event.payload)

        elif event.event_type == EventType.AGENT_HEARTBEAT:
            agent_name = event.payload.get("name")
            if agent_name:
                self._agent_heartbeats[agent_name] = datetime.now()

        elif event.event_type in (EventType.AGENT_STARTED, EventType.AGENT_STOPPED):
            self.logger.info(
                "Agent status change",
                event_type=event.event_type.value,
                agent=event.source_agent,
            )

    async def _process_signal(self, signal_data: dict) -> None:
        """Process and store a signal."""
        try:
            signal = Signal(
                symbol=signal_data["symbol"],
                direction=SignalDirection[signal_data["direction"].upper()],
                strength=signal_data["strength"],
                timeframe=SignalTimeframe(signal_data["timeframe"]),
                source_agent=signal_data["source_agent"],
                indicators=signal_data.get("indicators", {}),
                explanation=signal_data.get("explanation", ""),
                timestamp=datetime.fromisoformat(signal_data["timestamp"])
                if "timestamp" in signal_data
                else datetime.now(),
            )

            # Check for duplicate signals (same symbol, direction, and similar explanation)
            existing_signals = self._signals[signal.symbol]
            is_duplicate = any(
                s.direction == signal.direction and
                s.source_agent == signal.source_agent and
                s.explanation[:50] == signal.explanation[:50]  # Compare first 50 chars
                for s in existing_signals
            )

            if not is_duplicate:
                self._signals[signal.symbol].append(signal)
                self.logger.debug(
                    "Signal received",
                    symbol=signal.symbol,
                    direction=signal.direction.name,
                    source=signal.source_agent,
                )
            else:
                self.logger.debug(
                    "Duplicate signal ignored",
                    symbol=signal.symbol,
                    direction=signal.direction.name,
                )

        except Exception as e:
            self.logger.warning("Failed to process signal", error=str(e))

    async def _process_sentiment(self, payload: dict) -> None:
        """Convert sentiment data to a signal."""
        symbol = payload.get("symbol")
        sentiment = payload.get("sentiment", {})

        if not symbol or symbol == "MARKET":
            return

        score = sentiment.get("sentiment_score", 0)

        # Only create signal for significant sentiment
        if abs(score) < 0.3:
            return

        direction = SignalDirection.BUY if score > 0 else SignalDirection.SELL
        strength = min(0.8, abs(score))

        signal = Signal(
            symbol=symbol,
            direction=direction,
            strength=strength,
            timeframe=SignalTimeframe.SHORT_TERM,
            source_agent="sentiment_analyst",
            indicators=sentiment,
            explanation=f"Sentiment score: {score:.2f}",
        )

        self._signals[symbol].append(signal)

    async def process(self) -> None:
        """Generate predictions from accumulated signals."""
        self.logger.info("Generating predictions")

        # Clean up expired signals and predictions
        self._cleanup_signals()
        self._cleanup_predictions()

        # Generate predictions for each symbol with signals
        predictions_generated = 0
        predictions_updated = 0

        for symbol, signals in self._signals.items():
            if not signals:
                continue

            try:
                prediction = await self._generate_prediction(symbol, signals)
                if prediction:
                    # Check if this is a new or updated prediction
                    is_new = symbol not in self._predictions
                    self._predictions[symbol] = prediction

                    if is_new:
                        predictions_generated += 1
                    else:
                        predictions_updated += 1

                    # Publish prediction
                    await self.publish_event(
                        EventType.PREDICTION_READY,
                        prediction.to_dict(),
                        priority=2,
                    )

                    # Generate alert for high-confidence predictions
                    if prediction.confidence > 0.7:
                        await self._generate_alert(prediction)

            except Exception as e:
                self.logger.error(
                    "Prediction generation error", symbol=symbol, error=str(e)
                )

        self.logger.info(
            "Predictions processed",
            new=predictions_generated,
            updated=predictions_updated,
            total=len(self._predictions),
            symbols_with_signals=list(self._signals.keys()),
        )

    async def _generate_prediction(
        self, symbol: str, signals: list[Signal]
    ) -> Prediction | None:
        """Generate a prediction for a symbol."""
        # Get current price
        try:
            quote = await self.data_source.get_quote(symbol)
            current_price = quote.price if quote else 0
        except Exception:
            current_price = 0

        if current_price <= 0:
            self.logger.warning("Could not get price for symbol", symbol=symbol)
            return None

        # Aggregate signals
        prediction = self.aggregator.aggregate(signals, symbol, current_price)

        return prediction

    async def _generate_alert(self, prediction: Prediction) -> None:
        """Generate an alert for significant predictions."""
        alert_type = "buy" if prediction.direction.value > 0 else "sell"

        await self.publish_event(
            EventType.ALERT_GENERATED,
            {
                "type": alert_type,
                "symbol": prediction.symbol,
                "direction": prediction.direction.name,
                "confidence": prediction.confidence,
                "price_target": prediction.price_target,
                "stop_loss": prediction.stop_loss,
                "summary": prediction.summary,
                "timestamp": datetime.now().isoformat(),
            },
            priority=1,
        )

        self.logger.info(
            "Alert generated",
            symbol=prediction.symbol,
            type=alert_type,
            confidence=prediction.confidence,
        )

    def _cleanup_signals(self) -> None:
        """Remove expired signals."""
        cutoff = datetime.now() - self._signal_expiry

        for symbol in list(self._signals.keys()):
            self._signals[symbol] = [
                s for s in self._signals[symbol] if s.timestamp > cutoff
            ]

            # Remove empty entries
            if not self._signals[symbol]:
                del self._signals[symbol]

    def _cleanup_predictions(self) -> None:
        """Remove expired predictions (but keep them longer than signals)."""
        cutoff = datetime.now() - self._prediction_expiry

        expired = [
            symbol for symbol, pred in self._predictions.items()
            if pred.timestamp < cutoff
        ]

        for symbol in expired:
            del self._predictions[symbol]
            self.logger.debug("Prediction expired", symbol=symbol)

    def get_predictions(self) -> dict[str, Prediction]:
        """Get all current predictions."""
        return self._predictions.copy()

    def get_prediction(self, symbol: str) -> Prediction | None:
        """Get prediction for a specific symbol."""
        return self._predictions.get(symbol)

    def get_top_predictions(self, limit: int = 10) -> list[Prediction]:
        """Get top predictions by confidence."""
        predictions = list(self._predictions.values())
        predictions.sort(key=lambda p: p.confidence, reverse=True)
        return predictions[:limit]
