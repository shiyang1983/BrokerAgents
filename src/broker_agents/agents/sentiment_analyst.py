"""Sentiment Analyst Agent - Analyzes news and social sentiment."""

from datetime import datetime
from typing import Any

import structlog

from broker_agents.analysis.prediction.signals import SentimentSignalGenerator
from broker_agents.analysis.sentiment.finbert import SentimentAnalyzer, aggregate_sentiments
from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import Event, EventBus, EventType
from broker_agents.data.sources.finnhub_source import get_finnhub_source

logger = structlog.get_logger()


class SentimentAnalystAgent(BaseAgent):
    """Agent that analyzes sentiment from news and other sources."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float | None = None,
    ):
        settings = get_settings()
        super().__init__(
            name="sentiment_analyst",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds
            or settings.sentiment_analysis_interval_minutes * 60,
        )
        self.finnhub = get_finnhub_source()
        self.watchlist = settings.default_watchlist.copy()
        self.sentiment_analyzer = SentimentAnalyzer(preload=False)
        self.signal_generator = SentimentSignalGenerator()

        # Track symbols for analysis
        self._pending_symbols: set[str] = set()

    def get_subscribed_events(self) -> list[EventType]:
        """Subscribe to relevant events."""
        return [EventType.NEWS_ITEM, EventType.TOP_MOVERS_DETECTED]

    async def handle_event(self, event: Event) -> None:
        """Handle incoming events."""
        if event.event_type == EventType.TOP_MOVERS_DETECTED:
            # Add top movers for sentiment analysis
            for category in ["gainers", "losers"]:
                for stock in event.payload.get(category, [])[:3]:
                    symbol = stock.get("symbol")
                    if symbol:
                        self._pending_symbols.add(symbol)

        elif event.event_type == EventType.NEWS_ITEM:
            # Analyze news item immediately
            symbol = event.payload.get("symbol")
            text = event.payload.get("text") or event.payload.get("headline")
            if symbol and text:
                sentiment = self.sentiment_analyzer.analyze(text)
                await self._publish_sentiment(symbol, sentiment, "news")

    async def process(self) -> None:
        """Analyze sentiment for watchlist and pending symbols."""
        self.logger.info("Starting sentiment analysis")

        # Combine watchlist and pending
        symbols = set(self.watchlist) | self._pending_symbols
        self._pending_symbols.clear()

        for symbol in symbols:
            try:
                await self._analyze_symbol(symbol)
            except Exception as e:
                self.logger.error(
                    "Sentiment analysis error", symbol=symbol, error=str(e)
                )

        # Also analyze general market news
        await self._analyze_market_news()

        self.logger.info(
            "Sentiment analysis completed", symbols_analyzed=len(symbols)
        )

    async def _analyze_symbol(self, symbol: str) -> None:
        """Analyze sentiment for a specific symbol."""
        # Get company news
        news = await self.finnhub.get_company_news(symbol)

        if not news:
            return

        # Extract headlines and summaries
        texts = []
        for article in news[:10]:  # Limit to recent 10 articles
            headline = article.get("headline", "")
            summary = article.get("summary", "")
            if headline:
                texts.append(headline)
            if summary:
                texts.append(summary[:500])  # Limit summary length

        if not texts:
            return

        # Analyze sentiment
        sentiments = self.sentiment_analyzer.analyze_batch(texts)
        aggregated = aggregate_sentiments(sentiments)

        # Publish sentiment score
        await self.publish_event(
            EventType.SENTIMENT_SCORE,
            {
                "symbol": symbol,
                "sentiment": aggregated,
                "source": "news",
                "article_count": len(news),
                "timestamp": datetime.now().isoformat(),
            },
            priority=5,
        )

        # Generate signal if sentiment is significant
        signal = self.signal_generator.generate_signal(symbol, aggregated, "news")
        if signal:
            await self.publish_event(
                EventType.SIGNAL_GENERATED,
                signal.to_dict(),
                priority=5,
            )

        # Check for sentiment shifts
        await self._check_sentiment_shift(symbol, aggregated)

    async def _analyze_market_news(self) -> None:
        """Analyze general market news."""
        news = await self.finnhub.get_market_news("general")

        if not news:
            return

        texts = [
            article.get("headline", "")
            for article in news[:15]
            if article.get("headline")
        ]

        if not texts:
            return

        sentiments = self.sentiment_analyzer.analyze_batch(texts)
        aggregated = aggregate_sentiments(sentiments)

        await self.publish_event(
            EventType.SENTIMENT_SCORE,
            {
                "symbol": "MARKET",
                "sentiment": aggregated,
                "source": "market_news",
                "article_count": len(news),
                "timestamp": datetime.now().isoformat(),
            },
            priority=6,
        )

    async def _publish_sentiment(
        self, symbol: str, sentiment: dict, source: str
    ) -> None:
        """Publish individual sentiment result."""
        await self.publish_event(
            EventType.SENTIMENT_SCORE,
            {
                "symbol": symbol,
                "sentiment": sentiment,
                "source": source,
                "timestamp": datetime.now().isoformat(),
            },
            priority=6,
        )

    async def _check_sentiment_shift(self, symbol: str, current: dict) -> None:
        """Check for significant sentiment shifts."""
        score = current.get("sentiment_score", 0)

        # Significant positive or negative sentiment
        if abs(score) > 0.4:
            direction = "positive" if score > 0 else "negative"
            await self.publish_event(
                EventType.SENTIMENT_SHIFT,
                {
                    "symbol": symbol,
                    "direction": direction,
                    "score": score,
                    "details": current,
                },
                priority=3,
            )
