"""Market Scanner Agent - Monitors market segments and identifies top performers."""

from datetime import datetime
from typing import Any

import structlog

from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import EventBus, EventType
from broker_agents.data.sources.yfinance_source import get_yfinance_source

logger = structlog.get_logger()


class MarketScannerAgent(BaseAgent):
    """Agent that monitors market segments and identifies top performers."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float | None = None,
    ):
        settings = get_settings()
        super().__init__(
            name="market_scanner",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds
            or settings.market_scan_interval_minutes * 60,
        )
        self.data_source = get_yfinance_source()
        self.watchlist = settings.default_watchlist
        self.segments = settings.market_segments

    def get_subscribed_events(self) -> list[EventType]:
        """Market scanner doesn't subscribe to events, it generates them."""
        return []

    async def process(self) -> None:
        """Scan markets and publish findings."""
        self.logger.info("Starting market scan")

        try:
            # Get top movers
            movers = await self.data_source.get_top_movers(limit=10)

            if movers:
                await self.publish_event(
                    EventType.TOP_MOVERS_DETECTED,
                    {
                        "gainers": movers.get("gainers", []),
                        "losers": movers.get("losers", []),
                        "most_active": movers.get("most_active", []),
                        "timestamp": datetime.now().isoformat(),
                    },
                    priority=4,
                )

            # Scan watchlist
            await self._scan_watchlist()

            # Scan market segments
            await self._scan_segments()

            self.logger.info("Market scan completed")

        except Exception as e:
            self.logger.error("Market scan error", error=str(e))
            raise

    async def _scan_watchlist(self) -> None:
        """Scan watchlist stocks."""
        for symbol in self.watchlist:
            try:
                quote = await self.data_source.get_quote(symbol)

                if quote and quote.price > 0:
                    # Publish significant moves (>2%)
                    if abs(quote.change_percent) >= 2.0:
                        await self.publish_event(
                            EventType.MARKET_DATA_UPDATE,
                            {
                                "symbol": symbol,
                                "price": quote.price,
                                "change": quote.change,
                                "change_percent": quote.change_percent,
                                "volume": quote.volume,
                                "significant": True,
                            },
                            priority=5,
                        )

            except Exception as e:
                self.logger.warning(
                    "Failed to scan symbol", symbol=symbol, error=str(e)
                )

    async def _scan_segments(self) -> None:
        """Scan market segment ETFs."""
        segment_data = []

        for symbol in self.segments:
            try:
                quote = await self.data_source.get_quote(symbol)
                if quote and quote.price > 0:
                    segment_data.append({
                        "symbol": symbol,
                        "price": quote.price,
                        "change": quote.change,
                        "change_percent": quote.change_percent,
                    })
            except Exception as e:
                self.logger.warning(
                    "Failed to scan segment", symbol=symbol, error=str(e)
                )

        if segment_data:
            # Sort by performance
            segment_data.sort(key=lambda x: x["change_percent"], reverse=True)

            await self.publish_event(
                EventType.SEGMENT_UPDATE,
                {
                    "segments": segment_data,
                    "top_performer": segment_data[0] if segment_data else None,
                    "worst_performer": segment_data[-1] if segment_data else None,
                    "timestamp": datetime.now().isoformat(),
                },
                priority=5,
            )

    async def handle_event(self, event: Any) -> None:
        """Handle incoming events (not used by this agent)."""
        pass
