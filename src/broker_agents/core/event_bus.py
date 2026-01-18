"""Async event bus for agent communication."""

import asyncio
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Coroutine

import structlog

logger = structlog.get_logger()


class EventType(Enum):
    """Event types for agent communication."""

    # Market events
    MARKET_DATA_UPDATE = "market_data_update"
    TOP_MOVERS_DETECTED = "top_movers_detected"
    SEGMENT_UPDATE = "segment_update"

    # Technical events
    TECHNICAL_SIGNAL = "technical_signal"
    PATTERN_DETECTED = "pattern_detected"
    TREND_CHANGE = "trend_change"

    # Sentiment events
    SENTIMENT_SCORE = "sentiment_score"
    SENTIMENT_SHIFT = "sentiment_shift"
    NEWS_ITEM = "news_item"

    # IPO events
    NEW_IPO_DETECTED = "new_ipo_detected"
    IPO_PERFORMANCE_UPDATE = "ipo_performance_update"

    # Prediction events
    SIGNAL_GENERATED = "signal_generated"
    PREDICTION_READY = "prediction_ready"

    # System events
    ALERT_GENERATED = "alert_generated"
    AGENT_STARTED = "agent_started"
    AGENT_STOPPED = "agent_stopped"
    AGENT_HEARTBEAT = "agent_heartbeat"
    AGENT_ERROR = "agent_error"


@dataclass
class Event:
    """Event data structure for agent communication."""

    event_type: EventType
    source_agent: str
    payload: dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    priority: int = 5  # 1 (highest) to 10 (lowest)

    def to_dict(self) -> dict[str, Any]:
        """Convert event to dictionary for serialization."""
        return {
            "event_type": self.event_type.value,
            "source_agent": self.source_agent,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
            "correlation_id": self.correlation_id,
            "priority": self.priority,
        }

    def __lt__(self, other: "Event") -> bool:
        """Compare events by priority for priority queue."""
        return self.priority < other.priority


EventHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """Async event bus with pub/sub pattern for agent communication."""

    def __init__(self, max_queue_size: int = 1000):
        self._subscribers: dict[EventType, list[EventHandler]] = defaultdict(list)
        self._global_subscribers: list[EventHandler] = []
        self._queue: asyncio.PriorityQueue[tuple[int, Event]] = asyncio.PriorityQueue(
            maxsize=max_queue_size
        )
        self._running: bool = False
        self._process_task: asyncio.Task | None = None
        self._event_history: list[Event] = []
        self._max_history: int = 100

    def subscribe(self, event_type: EventType, handler: EventHandler) -> None:
        """Subscribe a handler to a specific event type."""
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)
            logger.debug("Handler subscribed", event_type=event_type.value)

    def subscribe_all(self, handler: EventHandler) -> None:
        """Subscribe a handler to all events."""
        if handler not in self._global_subscribers:
            self._global_subscribers.append(handler)
            logger.debug("Global handler subscribed")

    def unsubscribe(self, event_type: EventType, handler: EventHandler) -> None:
        """Unsubscribe a handler from an event type."""
        if handler in self._subscribers[event_type]:
            self._subscribers[event_type].remove(handler)
            logger.debug("Handler unsubscribed", event_type=event_type.value)

    def unsubscribe_all(self, handler: EventHandler) -> None:
        """Unsubscribe a handler from all events."""
        if handler in self._global_subscribers:
            self._global_subscribers.remove(handler)

        for event_type in self._subscribers:
            if handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)

    async def publish(self, event: Event) -> None:
        """Publish an event to the bus."""
        await self._queue.put((event.priority, event))
        logger.debug(
            "Event published",
            event_type=event.event_type.value,
            source=event.source_agent,
        )

    async def _process_events(self) -> None:
        """Process events from the queue."""
        while self._running:
            try:
                _, event = await asyncio.wait_for(
                    self._queue.get(), timeout=1.0
                )

                # Store in history
                self._event_history.append(event)
                if len(self._event_history) > self._max_history:
                    self._event_history.pop(0)

                # Dispatch to type-specific handlers
                handlers = self._subscribers.get(event.event_type, [])
                for handler in handlers:
                    try:
                        await handler(event)
                    except Exception as e:
                        logger.error(
                            "Handler error",
                            handler=handler.__name__,
                            error=str(e),
                        )

                # Dispatch to global handlers
                for handler in self._global_subscribers:
                    try:
                        await handler(event)
                    except Exception as e:
                        logger.error(
                            "Global handler error",
                            handler=handler.__name__,
                            error=str(e),
                        )

                self._queue.task_done()

            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def start(self) -> None:
        """Start the event bus processing loop."""
        if self._running:
            return

        self._running = True
        self._process_task = asyncio.create_task(self._process_events())
        logger.info("Event bus started")

    async def stop(self) -> None:
        """Stop the event bus gracefully."""
        self._running = False

        if self._process_task:
            self._process_task.cancel()
            try:
                await self._process_task
            except asyncio.CancelledError:
                pass

        logger.info("Event bus stopped")

    def get_history(self, limit: int = 50) -> list[Event]:
        """Get recent event history."""
        return self._event_history[-limit:]

    @property
    def is_running(self) -> bool:
        """Check if event bus is running."""
        return self._running

    @property
    def queue_size(self) -> int:
        """Get current queue size."""
        return self._queue.qsize()


# Global event bus instance
_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance."""
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
