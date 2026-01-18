"""Technical Analyst Agent - Calculates indicators and generates technical signals."""

from datetime import datetime
from typing import Any

import structlog

from broker_agents.analysis.prediction.signals import (
    Signal,
    TechnicalSignalGenerator,
)
from broker_agents.analysis.technical.indicators import (
    calculate_indicators,
    detect_momentum,
    detect_trend,
    detect_volatility,
    get_latest_indicators,
)
from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import Event, EventBus, EventType
from broker_agents.data.sources.yfinance_source import get_yfinance_source

logger = structlog.get_logger()


class TechnicalAnalystAgent(BaseAgent):
    """Agent that performs technical analysis on stocks."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float | None = None,
    ):
        settings = get_settings()
        super().__init__(
            name="technical_analyst",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds
            or settings.technical_analysis_interval_minutes * 60,
        )
        self.data_source = get_yfinance_source()
        self.watchlist = settings.default_watchlist.copy()
        self.signal_generator = TechnicalSignalGenerator()

        # Track symbols that need analysis
        self._pending_symbols: set[str] = set()

    def get_subscribed_events(self) -> list[EventType]:
        """Subscribe to market data updates."""
        return [EventType.MARKET_DATA_UPDATE, EventType.TOP_MOVERS_DETECTED]

    async def handle_event(self, event: Event) -> None:
        """Handle incoming market events."""
        if event.event_type == EventType.MARKET_DATA_UPDATE:
            symbol = event.payload.get("symbol")
            if symbol:
                self._pending_symbols.add(symbol)

        elif event.event_type == EventType.TOP_MOVERS_DETECTED:
            # Add top movers to analysis queue
            for category in ["gainers", "losers"]:
                for stock in event.payload.get(category, [])[:5]:
                    symbol = stock.get("symbol")
                    if symbol:
                        self._pending_symbols.add(symbol)

    async def process(self) -> None:
        """Analyze stocks and generate technical signals."""
        self.logger.info("Starting technical analysis")

        # Combine watchlist and pending symbols
        symbols_to_analyze = set(self.watchlist) | self._pending_symbols
        self._pending_symbols.clear()

        for symbol in symbols_to_analyze:
            try:
                await self._analyze_symbol(symbol)
            except Exception as e:
                self.logger.error(
                    "Analysis error", symbol=symbol, error=str(e)
                )

        self.logger.info(
            "Technical analysis completed", symbols_analyzed=len(symbols_to_analyze)
        )

    async def _analyze_symbol(self, symbol: str) -> None:
        """Perform technical analysis on a single symbol."""
        # Get historical data
        df = await self.data_source.get_historical_data(
            symbol, period="6mo", interval="1d"
        )

        if df.empty:
            self.logger.warning("No data for symbol", symbol=symbol)
            return

        # Calculate indicators
        df = calculate_indicators(df)

        # Get latest indicator values
        indicators = get_latest_indicators(df)

        # Detect trend
        trend = detect_trend(df)

        # Detect momentum
        momentum = detect_momentum(df)

        # Detect volatility
        volatility = detect_volatility(df)

        # Generate signals
        signals = self.signal_generator.generate_signals(df, symbol)

        # Publish technical analysis results
        await self.publish_event(
            EventType.TECHNICAL_SIGNAL,
            {
                "symbol": symbol,
                "indicators": indicators,
                "trend": trend,
                "momentum": momentum,
                "volatility": volatility,
                "signals": [s.to_dict() for s in signals],
                "timestamp": datetime.now().isoformat(),
            },
            priority=4,
        )

        # Publish individual signals for aggregation
        for signal in signals:
            await self.publish_event(
                EventType.SIGNAL_GENERATED,
                signal.to_dict(),
                priority=5,
            )

        # Check for trend changes
        if trend.get("trend") in ["bullish", "bearish"]:
            strength = trend.get("strength", 0)
            if strength > 0.7:
                await self.publish_event(
                    EventType.TREND_CHANGE,
                    {
                        "symbol": symbol,
                        "trend": trend["trend"],
                        "strength": strength,
                        "details": trend,
                    },
                    priority=3,
                )
