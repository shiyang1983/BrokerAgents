"""Base agent class for all specialized agents."""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any

import structlog

from broker_agents.core.event_bus import Event, EventBus, EventType, get_event_bus

logger = structlog.get_logger()


class AgentStatus(Enum):
    """Agent lifecycle status."""

    INITIALIZED = "initialized"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class BaseAgent(ABC):
    """Abstract base class for all trading agents."""

    def __init__(
        self,
        name: str,
        event_bus: EventBus | None = None,
        run_interval_seconds: float = 60.0,
    ):
        self.name = name
        self.event_bus = event_bus or get_event_bus()
        self.run_interval = run_interval_seconds
        self._status = AgentStatus.INITIALIZED
        self._task: asyncio.Task | None = None
        self._last_run: datetime | None = None
        self._run_count: int = 0
        self._error_count: int = 0
        self._subscriptions: list[EventType] = []

        self.logger = logger.bind(agent=self.name)

    @property
    def status(self) -> AgentStatus:
        """Get current agent status."""
        return self._status

    @property
    def stats(self) -> dict[str, Any]:
        """Get agent statistics."""
        return {
            "name": self.name,
            "status": self._status.value,
            "last_run": self._last_run.isoformat() if self._last_run else None,
            "run_count": self._run_count,
            "error_count": self._error_count,
            "subscriptions": [s.value for s in self._subscriptions],
        }

    @abstractmethod
    async def process(self) -> None:
        """Main processing logic for the agent. Override in subclasses."""
        pass

    @abstractmethod
    def get_subscribed_events(self) -> list[EventType]:
        """Return list of event types this agent subscribes to."""
        pass

    async def handle_event(self, event: Event) -> None:
        """Handle incoming events. Override in subclasses if needed."""
        self.logger.debug(
            "Event received",
            event_type=event.event_type.value,
            source=event.source_agent,
        )

    async def publish_event(
        self,
        event_type: EventType,
        payload: dict[str, Any],
        priority: int = 5,
    ) -> None:
        """Publish an event to the event bus."""
        event = Event(
            event_type=event_type,
            source_agent=self.name,
            payload=payload,
            priority=priority,
        )
        await self.event_bus.publish(event)

    async def _setup_subscriptions(self) -> None:
        """Set up event subscriptions."""
        self._subscriptions = self.get_subscribed_events()
        for event_type in self._subscriptions:
            self.event_bus.subscribe(event_type, self.handle_event)
        self.logger.debug("Subscriptions set up", count=len(self._subscriptions))

    async def _teardown_subscriptions(self) -> None:
        """Remove event subscriptions."""
        for event_type in self._subscriptions:
            self.event_bus.unsubscribe(event_type, self.handle_event)
        self._subscriptions = []

    async def _run_loop(self) -> None:
        """Main run loop for the agent."""
        while self._status == AgentStatus.RUNNING:
            try:
                self._last_run = datetime.now()
                await self.process()
                self._run_count += 1

            except Exception as e:
                self._error_count += 1
                self.logger.error("Process error", error=str(e))
                await self.publish_event(
                    EventType.AGENT_ERROR,
                    {"error": str(e), "error_count": self._error_count},
                    priority=2,
                )

            # Wait for next interval
            try:
                await asyncio.sleep(self.run_interval)
            except asyncio.CancelledError:
                break

    async def start(self) -> None:
        """Start the agent."""
        if self._status in (AgentStatus.RUNNING, AgentStatus.STARTING):
            self.logger.warning("Agent already running")
            return

        self._status = AgentStatus.STARTING
        self.logger.info("Agent starting")

        # Set up subscriptions
        await self._setup_subscriptions()

        # Start the run loop
        self._status = AgentStatus.RUNNING
        self._task = asyncio.create_task(self._run_loop())

        # Publish started event
        await self.publish_event(
            EventType.AGENT_STARTED,
            {"status": self._status.value},
            priority=3,
        )

        self.logger.info("Agent started")

    async def stop(self) -> None:
        """Stop the agent gracefully."""
        if self._status not in (AgentStatus.RUNNING, AgentStatus.PAUSED):
            return

        self._status = AgentStatus.STOPPING
        self.logger.info("Agent stopping")

        # Cancel the task
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        # Teardown subscriptions
        await self._teardown_subscriptions()

        self._status = AgentStatus.STOPPED

        # Publish stopped event
        await self.publish_event(
            EventType.AGENT_STOPPED,
            {"status": self._status.value},
            priority=3,
        )

        self.logger.info("Agent stopped")

    async def pause(self) -> None:
        """Pause the agent."""
        if self._status != AgentStatus.RUNNING:
            return

        self._status = AgentStatus.PAUSED
        self.logger.info("Agent paused")

    async def resume(self) -> None:
        """Resume a paused agent."""
        if self._status != AgentStatus.PAUSED:
            return

        self._status = AgentStatus.RUNNING
        self.logger.info("Agent resumed")

    async def heartbeat(self) -> None:
        """Send heartbeat event."""
        await self.publish_event(
            EventType.AGENT_HEARTBEAT,
            self.stats,
            priority=10,
        )
