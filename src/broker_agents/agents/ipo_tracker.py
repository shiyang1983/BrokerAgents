"""IPO Tracker Agent - Monitors upcoming and recent IPOs."""

from datetime import datetime, timedelta
from typing import Any

import structlog

from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import Event, EventBus, EventType
from broker_agents.data.sources.finnhub_source import get_finnhub_source

logger = structlog.get_logger()


class IPOTrackerAgent(BaseAgent):
    """Agent that tracks IPO calendar and monitors new listings."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float | None = None,
    ):
        settings = get_settings()
        super().__init__(
            name="ipo_tracker",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds
            or settings.ipo_check_interval_hours * 3600,
        )
        self.finnhub = get_finnhub_source()

        # Track known IPOs to detect new ones
        self._known_ipos: set[str] = set()

        # Store top IPOs with popularity scores
        self._top_ipos: list[dict] = []

    def get_subscribed_events(self) -> list[EventType]:
        """IPO tracker doesn't subscribe to events."""
        return []

    async def handle_event(self, event: Event) -> None:
        """Handle incoming events (not used)."""
        pass

    def get_top_ipos(self, limit: int = 10) -> list[dict]:
        """Get top IPOs by popularity score."""
        return self._top_ipos[:limit]

    async def process(self) -> None:
        """Check IPO calendar and track recent IPOs."""
        self.logger.info("Checking IPO calendar")

        try:
            # Get upcoming IPOs
            upcoming = await self._get_upcoming_ipos()

            # Get recent IPOs
            recent = await self._get_recent_ipos()

            # Detect new IPOs
            await self._detect_new_ipos(upcoming)

            # Calculate popularity scores and update top IPOs
            await self._update_top_ipos(upcoming)

            # Generate reminders for top 10 IPOs
            await self._generate_ipo_reminders()

            # Publish IPO calendar update
            await self.publish_event(
                EventType.IPO_PERFORMANCE_UPDATE,
                {
                    "upcoming": upcoming,
                    "recent": recent,
                    "top_ipos": self._top_ipos[:10],
                    "total_upcoming": len(upcoming),
                    "total_recent": len(recent),
                    "timestamp": datetime.now().isoformat(),
                },
                priority=5,
            )

            self.logger.info(
                "IPO check completed",
                upcoming=len(upcoming),
                recent=len(recent),
                top_ipos=len(self._top_ipos),
            )

        except Exception as e:
            self.logger.error("IPO tracking error", error=str(e))
            raise

    async def _get_upcoming_ipos(self) -> list[dict]:
        """Get upcoming IPOs from calendar."""
        now = datetime.now()
        future = now + timedelta(days=30)

        ipos = await self.finnhub.get_ipo_calendar(
            from_date=now,
            to_date=future,
        )

        # Filter and enrich data
        upcoming = []
        for ipo in ipos:
            if ipo.get("symbol"):
                upcoming.append({
                    "symbol": ipo.get("symbol"),
                    "company_name": ipo.get("company_name", "Unknown"),
                    "ipo_date": ipo.get("ipo_date"),
                    "price_range": {
                        "low": ipo.get("price_range_low"),
                        "high": ipo.get("price_range_high"),
                    },
                    "shares_offered": ipo.get("shares_offered"),
                    "status": ipo.get("status", "upcoming"),
                    "exchange": ipo.get("exchange"),
                })

        return upcoming

    async def _get_recent_ipos(self) -> list[dict]:
        """Get recent IPOs and their performance."""
        now = datetime.now()
        past = now - timedelta(days=30)

        ipos = await self.finnhub.get_ipo_calendar(
            from_date=past,
            to_date=now,
        )

        recent = []
        for ipo in ipos:
            symbol = ipo.get("symbol")
            if not symbol:
                continue

            ipo_data = {
                "symbol": symbol,
                "company_name": ipo.get("company_name", "Unknown"),
                "ipo_date": ipo.get("ipo_date"),
                "offer_price": ipo.get("offer_price"),
                "status": "trading",
            }

            # Try to get current performance
            try:
                from broker_agents.data.sources.yfinance_source import get_yfinance_source
                yf = get_yfinance_source()
                quote = await yf.get_quote(symbol)

                if quote and quote.price > 0:
                    offer_price = ipo.get("offer_price") or ipo.get("price_range_high")
                    if offer_price:
                        gain = ((quote.price - offer_price) / offer_price) * 100
                        ipo_data["current_price"] = quote.price
                        ipo_data["gain_from_ipo"] = round(gain, 2)
                        ipo_data["volume"] = quote.volume

            except Exception:
                pass

            recent.append(ipo_data)

        # Sort by gain
        recent.sort(
            key=lambda x: x.get("gain_from_ipo", 0),
            reverse=True,
        )

        return recent

    async def _detect_new_ipos(self, ipos: list[dict]) -> None:
        """Detect newly announced IPOs."""
        for ipo in ipos:
            symbol = ipo.get("symbol")
            if symbol and symbol not in self._known_ipos:
                self._known_ipos.add(symbol)

                # Publish new IPO detected event
                await self.publish_event(
                    EventType.NEW_IPO_DETECTED,
                    {
                        "symbol": symbol,
                        "company_name": ipo.get("company_name"),
                        "ipo_date": ipo.get("ipo_date"),
                        "price_range": ipo.get("price_range"),
                        "exchange": ipo.get("exchange"),
                    },
                    priority=3,
                )

                self.logger.info(
                    "New IPO detected",
                    symbol=symbol,
                    company=ipo.get("company_name"),
                )

    async def _update_top_ipos(self, upcoming: list[dict]) -> None:
        """Calculate popularity scores and update top IPOs list."""
        scored_ipos = []

        for ipo in upcoming:
            symbol = ipo.get("symbol")
            if not symbol:
                continue

            # Calculate popularity score based on various factors
            score = 0.0

            # Factor 1: Price range indicates company size (higher = more popular)
            price_high = ipo.get("price_range", {}).get("high") or 0
            if price_high > 50:
                score += 30
            elif price_high > 25:
                score += 20
            elif price_high > 10:
                score += 10

            # Factor 2: Shares offered (more shares = larger IPO)
            shares = ipo.get("shares_offered") or 0
            if shares > 50_000_000:
                score += 30
            elif shares > 20_000_000:
                score += 20
            elif shares > 5_000_000:
                score += 10

            # Factor 3: Days until IPO (closer = more urgent)
            ipo_date_str = ipo.get("ipo_date")
            if ipo_date_str:
                try:
                    ipo_date = datetime.fromisoformat(ipo_date_str.replace("Z", "+00:00"))
                    days_until = (ipo_date - datetime.now(ipo_date.tzinfo)).days
                    if days_until <= 3:
                        score += 40
                    elif days_until <= 7:
                        score += 25
                    elif days_until <= 14:
                        score += 15
                    ipo["days_until_ipo"] = max(0, days_until)
                except Exception:
                    ipo["days_until_ipo"] = None

            # Factor 4: Exchange (major exchanges get bonus)
            exchange = ipo.get("exchange", "").upper()
            if exchange in ("NYSE", "NASDAQ"):
                score += 20
            elif exchange in ("AMEX", "ARCA"):
                score += 10

            ipo["popularity_score"] = score
            scored_ipos.append(ipo)

        # Sort by popularity score
        scored_ipos.sort(key=lambda x: x.get("popularity_score", 0), reverse=True)
        self._top_ipos = scored_ipos

    async def _generate_ipo_reminders(self) -> None:
        """Generate reminders for top 10 IPOs happening soon."""
        now = datetime.now()
        reminders_generated = 0

        for ipo in self._top_ipos[:10]:
            symbol = ipo.get("symbol")
            days_until = ipo.get("days_until_ipo")

            if days_until is None:
                continue

            # Generate reminder for IPOs happening within 7 days
            if days_until <= 7:
                reminder_type = "imminent" if days_until <= 1 else "upcoming"

                await self.publish_event(
                    EventType.ALERT_GENERATED,
                    {
                        "type": "ipo_reminder",
                        "symbol": symbol,
                        "company_name": ipo.get("company_name"),
                        "ipo_date": ipo.get("ipo_date"),
                        "days_until": days_until,
                        "reminder_type": reminder_type,
                        "price_range": ipo.get("price_range"),
                        "popularity_score": ipo.get("popularity_score"),
                        "message": f"IPO Alert: {ipo.get('company_name', symbol)} ({symbol}) "
                                   f"{'is IPOing TODAY!' if days_until == 0 else f'IPOs in {days_until} day(s)'}",
                        "timestamp": now.isoformat(),
                    },
                    priority=2 if days_until <= 1 else 4,
                )
                reminders_generated += 1

        if reminders_generated > 0:
            self.logger.info("IPO reminders generated", count=reminders_generated)
