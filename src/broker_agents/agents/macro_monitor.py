"""Macroeconomic Monitor Agent - Tracks key economic indicators."""

from datetime import datetime, timedelta
from typing import Any, Optional

import httpx
import structlog

from broker_agents.config import get_settings
from broker_agents.core.base_agent import BaseAgent
from broker_agents.core.event_bus import Event, EventBus, EventType

logger = structlog.get_logger()


class MacroMonitorAgent(BaseAgent):
    """Agent that monitors macroeconomic indicators and assesses market impact."""

    # Key economic indicators to track
    INDICATORS = {
        "fed_rate": {
            "name": "Federal Funds Rate",
            "impact": "Higher rates = bearish for stocks",
            "bullish_threshold": -0.25,  # Rate cut
            "bearish_threshold": 0.25,    # Rate hike
        },
        "inflation": {
            "name": "Inflation Rate (CPI YoY)",
            "impact": "High inflation = bearish, falling = bullish",
            "bullish_threshold": 2.0,
            "bearish_threshold": 4.0,
        },
        "gdp_growth": {
            "name": "GDP Growth Rate",
            "impact": "Positive growth = bullish",
            "bullish_threshold": 2.0,
            "bearish_threshold": 0.0,
        },
        "unemployment": {
            "name": "Unemployment Rate",
            "impact": "Low unemployment = bullish",
            "bullish_threshold": 4.0,
            "bearish_threshold": 6.0,
        },
        "consumer_confidence": {
            "name": "Consumer Confidence Index",
            "impact": "High confidence = bullish",
            "bullish_threshold": 100,
            "bearish_threshold": 80,
        },
    }

    def __init__(
        self,
        event_bus: EventBus | None = None,
        run_interval_seconds: float = 3600.0,  # Run every hour
    ):
        super().__init__(
            name="macro_monitor",
            event_bus=event_bus,
            run_interval_seconds=run_interval_seconds,
        )

        # Store latest indicator values
        self._indicators: dict[str, dict] = {}
        self._market_outlook: str = "neutral"
        self._last_update: Optional[datetime] = None

    def get_subscribed_events(self) -> list[EventType]:
        """Subscribe to market-related events."""
        return [EventType.MARKET_DATA_UPDATE]

    async def handle_event(self, event: Event) -> None:
        """Handle market events that might affect macro analysis."""
        pass

    def get_macro_summary(self) -> dict:
        """Get current macroeconomic summary."""
        return {
            "indicators": self._indicators,
            "market_outlook": self._market_outlook,
            "last_updated": self._last_update.isoformat() if self._last_update else None,
        }

    async def process(self) -> None:
        """Fetch and analyze macroeconomic indicators."""
        self.logger.info("Fetching macroeconomic data")

        try:
            # Fetch economic data from free sources
            await self._fetch_fred_data()

            # Analyze overall market outlook
            self._analyze_market_outlook()

            # Generate signals based on macro conditions
            await self._generate_macro_signals()

            # Publish macro update event
            await self.publish_event(
                EventType.MARKET_DATA_UPDATE,
                {
                    "type": "macro_update",
                    "indicators": self._indicators,
                    "market_outlook": self._market_outlook,
                    "timestamp": datetime.now().isoformat(),
                },
                priority=4,
            )

            self._last_update = datetime.now()

            self.logger.info(
                "Macro analysis completed",
                outlook=self._market_outlook,
                indicators_count=len(self._indicators),
            )

        except Exception as e:
            self.logger.error("Macro monitoring error", error=str(e))
            # Don't raise - use cached/simulated data
            await self._use_simulated_data()

    async def _fetch_fred_data(self) -> None:
        """Fetch economic data from FRED API (Federal Reserve Economic Data)."""
        settings = get_settings()

        # FRED API series IDs for key indicators
        series_map = {
            "fed_rate": "FEDFUNDS",
            "inflation": "CPIAUCSL",
            "gdp_growth": "A191RL1Q225SBEA",
            "unemployment": "UNRATE",
            "consumer_confidence": "UMCSENT",
        }

        # Try to fetch from FRED (free tier available)
        fred_api_key = getattr(settings, "fred_api_key", None)

        if fred_api_key:
            async with httpx.AsyncClient() as client:
                for indicator_key, series_id in series_map.items():
                    try:
                        response = await client.get(
                            f"https://api.stlouisfed.org/fred/series/observations",
                            params={
                                "series_id": series_id,
                                "api_key": fred_api_key,
                                "file_type": "json",
                                "limit": 2,
                                "sort_order": "desc",
                            },
                            timeout=10.0,
                        )

                        if response.status_code == 200:
                            data = response.json()
                            observations = data.get("observations", [])
                            if observations:
                                latest = observations[0]
                                previous = observations[1] if len(observations) > 1 else None

                                value = float(latest.get("value", 0))
                                prev_value = float(previous.get("value", 0)) if previous else None

                                self._indicators[indicator_key] = {
                                    "name": self.INDICATORS[indicator_key]["name"],
                                    "value": value,
                                    "previous_value": prev_value,
                                    "change": value - prev_value if prev_value else None,
                                    "change_percent": ((value - prev_value) / prev_value * 100) if prev_value and prev_value != 0 else None,
                                    "period": latest.get("date", ""),
                                    "source": "FRED",
                                    "data_date": datetime.now(),
                                }

                    except Exception as e:
                        self.logger.warning(f"Failed to fetch {indicator_key}", error=str(e))
        else:
            # Use simulated/estimated data if no API key
            await self._use_simulated_data()

    async def _use_simulated_data(self) -> None:
        """Use simulated/estimated economic data when API is unavailable."""
        # Reasonable estimates based on typical economic conditions
        simulated_data = {
            "fed_rate": {
                "value": 5.25,
                "previous_value": 5.25,
                "period": datetime.now().strftime("%Y-%m"),
                "notes": "Estimated - Fed holding rates steady",
            },
            "inflation": {
                "value": 3.2,
                "previous_value": 3.5,
                "period": datetime.now().strftime("%Y-%m"),
                "notes": "Estimated - Inflation moderating",
            },
            "gdp_growth": {
                "value": 2.5,
                "previous_value": 2.8,
                "period": f"{datetime.now().year}-Q{(datetime.now().month - 1) // 3 + 1}",
                "notes": "Estimated - Moderate growth",
            },
            "unemployment": {
                "value": 3.9,
                "previous_value": 3.8,
                "period": datetime.now().strftime("%Y-%m"),
                "notes": "Estimated - Labor market tight",
            },
            "consumer_confidence": {
                "value": 102.5,
                "previous_value": 100.3,
                "period": datetime.now().strftime("%Y-%m"),
                "notes": "Estimated - Consumer sentiment stable",
            },
        }

        for indicator_key, data in simulated_data.items():
            self._indicators[indicator_key] = {
                "name": self.INDICATORS[indicator_key]["name"],
                "value": data["value"],
                "previous_value": data["previous_value"],
                "change": data["value"] - data["previous_value"],
                "change_percent": ((data["value"] - data["previous_value"]) / data["previous_value"] * 100)
                    if data["previous_value"] != 0 else 0,
                "period": data["period"],
                "source": "Estimated",
                "notes": data.get("notes"),
                "data_date": datetime.now(),
            }

    def _analyze_market_outlook(self) -> None:
        """Analyze overall market outlook based on indicators."""
        bullish_signals = 0
        bearish_signals = 0
        total_signals = 0

        for indicator_key, data in self._indicators.items():
            if indicator_key not in self.INDICATORS:
                continue

            config = self.INDICATORS[indicator_key]
            value = data.get("value", 0)
            change = data.get("change", 0)

            total_signals += 1

            # Assess each indicator
            if indicator_key == "fed_rate":
                # Rate cuts are bullish, hikes are bearish
                if change and change < config["bullish_threshold"]:
                    bullish_signals += 1
                    data["impact_assessment"] = "bullish"
                elif change and change > config["bearish_threshold"]:
                    bearish_signals += 1
                    data["impact_assessment"] = "bearish"
                else:
                    data["impact_assessment"] = "neutral"

            elif indicator_key == "inflation":
                # Low/falling inflation is bullish
                if value < config["bullish_threshold"]:
                    bullish_signals += 1
                    data["impact_assessment"] = "bullish"
                elif value > config["bearish_threshold"]:
                    bearish_signals += 1
                    data["impact_assessment"] = "bearish"
                else:
                    data["impact_assessment"] = "neutral"

            elif indicator_key == "gdp_growth":
                # Positive growth is bullish
                if value > config["bullish_threshold"]:
                    bullish_signals += 1
                    data["impact_assessment"] = "bullish"
                elif value < config["bearish_threshold"]:
                    bearish_signals += 1
                    data["impact_assessment"] = "bearish"
                else:
                    data["impact_assessment"] = "neutral"

            elif indicator_key == "unemployment":
                # Low unemployment is bullish
                if value < config["bullish_threshold"]:
                    bullish_signals += 1
                    data["impact_assessment"] = "bullish"
                elif value > config["bearish_threshold"]:
                    bearish_signals += 1
                    data["impact_assessment"] = "bearish"
                else:
                    data["impact_assessment"] = "neutral"

            elif indicator_key == "consumer_confidence":
                # High confidence is bullish
                if value > config["bullish_threshold"]:
                    bullish_signals += 1
                    data["impact_assessment"] = "bullish"
                elif value < config["bearish_threshold"]:
                    bearish_signals += 1
                    data["impact_assessment"] = "bearish"
                else:
                    data["impact_assessment"] = "neutral"

        # Determine overall outlook
        if total_signals > 0:
            bullish_ratio = bullish_signals / total_signals
            if bullish_ratio > 0.6:
                self._market_outlook = "bullish"
            elif bullish_ratio < 0.4:
                self._market_outlook = "bearish"
            else:
                self._market_outlook = "neutral"

    async def _generate_macro_signals(self) -> None:
        """Generate trading signals based on macro conditions."""
        signals = []

        # Generate signal based on overall outlook
        outlook_signal = {
            "bullish": ("buy", 0.4, "Macroeconomic conditions favor risk-on assets"),
            "bearish": ("sell", 0.4, "Macroeconomic headwinds suggest caution"),
            "neutral": ("neutral", 0.2, "Mixed macroeconomic signals - maintain current positions"),
        }

        direction, strength, explanation = outlook_signal.get(self._market_outlook, ("neutral", 0.2, ""))

        # Build detailed explanation
        indicator_details = []
        for key, data in self._indicators.items():
            if data.get("impact_assessment"):
                indicator_details.append(
                    f"- {data['name']}: {data['value']:.2f} ({data['impact_assessment']})"
                )

        full_explanation = (
            f"{explanation}\n\n"
            f"Key Economic Indicators:\n" + "\n".join(indicator_details)
        )

        await self.publish_event(
            EventType.SIGNAL_GENERATED,
            {
                "symbol": "MARKET",
                "direction": direction,
                "strength": strength,
                "timeframe": "medium_term",
                "source_agent": "macro_monitor",
                "indicators": {k: v.get("value") for k, v in self._indicators.items()},
                "explanation": full_explanation,
                "timestamp": datetime.now().isoformat(),
            },
            priority=5,
        )

        # Generate alerts for significant economic changes
        for indicator_key, data in self._indicators.items():
            change_pct = abs(data.get("change_percent", 0) or 0)
            if change_pct > 10:  # Significant change
                await self.publish_event(
                    EventType.ALERT_GENERATED,
                    {
                        "type": "macro_alert",
                        "indicator": data["name"],
                        "value": data["value"],
                        "change_percent": data.get("change_percent"),
                        "impact": data.get("impact_assessment", "neutral"),
                        "message": f"Significant change in {data['name']}: {data['value']:.2f} ({data.get('change_percent', 0):.1f}%)",
                        "timestamp": datetime.now().isoformat(),
                    },
                    priority=3,
                )
