"""Agent status API routes."""

from datetime import datetime

from fastapi import APIRouter

from broker_agents.core.event_bus import get_event_bus
from broker_agents.models.schemas import (
    AgentStatusSchema,
    AllAgentsStatusSchema,
    EventSchema,
)

router = APIRouter(prefix="/agents", tags=["agents"])


# Store agent references (populated when agents start)
_agents: dict = {}


def register_agent(agent):
    """Register an agent for status tracking."""
    _agents[agent.name] = agent


def unregister_agent(name: str):
    """Unregister an agent."""
    _agents.pop(name, None)


@router.get("/status", response_model=AllAgentsStatusSchema)
async def get_all_agents_status():
    """Get status of all agents."""
    event_bus = get_event_bus()

    agent_statuses = []

    # Get status from registered agents
    for name, agent in _agents.items():
        stats = agent.stats
        agent_statuses.append(
            AgentStatusSchema(
                name=stats["name"],
                status=stats["status"],
                last_run=datetime.fromisoformat(stats["last_run"])
                if stats["last_run"]
                else None,
                run_count=stats["run_count"],
                error_count=stats["error_count"],
                subscriptions=stats["subscriptions"],
            )
        )

    # If no agents registered, return default agent list
    if not agent_statuses:
        default_agents = [
            "market_scanner",
            "technical_analyst",
            "sentiment_analyst",
            "ipo_tracker",
            "chief_strategist",
        ]
        for name in default_agents:
            agent_statuses.append(
                AgentStatusSchema(
                    name=name,
                    status="unknown",
                    last_run=None,
                    run_count=0,
                    error_count=0,
                    subscriptions=[],
                )
            )

    return AllAgentsStatusSchema(
        agents=agent_statuses,
        event_bus_queue_size=event_bus.queue_size,
        is_running=event_bus.is_running,
    )


@router.get("/events", response_model=list[EventSchema])
async def get_recent_events(limit: int = 50):
    """Get recent system events."""
    event_bus = get_event_bus()
    events = event_bus.get_history(limit=limit)

    return [
        EventSchema(
            event_type=e.event_type.value,
            source_agent=e.source_agent,
            payload=e.payload,
            timestamp=e.timestamp,
            correlation_id=e.correlation_id,
            priority=e.priority,
        )
        for e in reversed(events)  # Most recent first
    ]


@router.get("/{agent_name}/status", response_model=AgentStatusSchema)
async def get_agent_status(agent_name: str):
    """Get status of a specific agent."""
    agent = _agents.get(agent_name)

    if agent:
        stats = agent.stats
        return AgentStatusSchema(
            name=stats["name"],
            status=stats["status"],
            last_run=datetime.fromisoformat(stats["last_run"])
            if stats["last_run"]
            else None,
            run_count=stats["run_count"],
            error_count=stats["error_count"],
            subscriptions=stats["subscriptions"],
        )

    # Return unknown status if agent not found
    return AgentStatusSchema(
        name=agent_name,
        status="unknown",
        last_run=None,
        run_count=0,
        error_count=0,
        subscriptions=[],
    )


@router.get("/{agent_name}/events")
async def get_agent_events(agent_name: str, limit: int = 20):
    """Get recent events from a specific agent."""
    event_bus = get_event_bus()
    all_events = event_bus.get_history(limit=200)

    # Filter events by agent
    agent_events = [
        {
            "event_type": e.event_type.value,
            "payload": e.payload,
            "timestamp": e.timestamp.isoformat(),
            "priority": e.priority,
        }
        for e in reversed(all_events)
        if e.source_agent == agent_name
    ][:limit]

    return {
        "agent_name": agent_name,
        "events": agent_events,
        "total": len(agent_events),
    }


@router.get("/{agent_name}/details")
async def get_agent_details(agent_name: str):
    """Get detailed information about a specific agent."""
    agent = _agents.get(agent_name)
    event_bus = get_event_bus()

    # Get agent stats
    if agent:
        stats = agent.stats

        # Get recent events from this agent
        all_events = event_bus.get_history(limit=100)
        agent_events = [
            {
                "event_type": e.event_type.value,
                "payload_preview": str(e.payload)[:200] + "..." if len(str(e.payload)) > 200 else str(e.payload),
                "timestamp": e.timestamp.isoformat(),
            }
            for e in reversed(all_events)
            if e.source_agent == agent_name
        ][:10]

        # Get events this agent subscribes to
        subscribed_events = stats.get("subscriptions", [])

        # Calculate uptime and performance metrics
        run_count = stats.get("run_count", 0)
        error_count = stats.get("error_count", 0)
        success_rate = ((run_count - error_count) / run_count * 100) if run_count > 0 else 0

        return {
            "name": stats["name"],
            "status": stats["status"],
            "last_run": stats["last_run"],
            "run_count": run_count,
            "error_count": error_count,
            "success_rate": round(success_rate, 1),
            "subscriptions": subscribed_events,
            "recent_events": agent_events,
            "description": _get_agent_description(agent_name),
            "responsibilities": _get_agent_responsibilities(agent_name),
        }

    return {
        "name": agent_name,
        "status": "unknown",
        "last_run": None,
        "run_count": 0,
        "error_count": 0,
        "success_rate": 0,
        "subscriptions": [],
        "recent_events": [],
        "description": _get_agent_description(agent_name),
        "responsibilities": _get_agent_responsibilities(agent_name),
    }


def _get_agent_description(agent_name: str) -> str:
    """Get description for an agent."""
    descriptions = {
        "market_scanner": "Monitors market segments and identifies top performing stocks, tracking sector ETFs and detecting significant price movements.",
        "technical_analyst": "Analyzes stocks using technical indicators including RSI, MACD, Bollinger Bands, moving averages, and generates trading signals.",
        "sentiment_analyst": "Analyzes news and social media sentiment using NLP/FinBERT to gauge market sentiment for stocks.",
        "ipo_tracker": "Monitors upcoming and recent IPOs, tracking their performance and identifying investment opportunities. Provides reminders for top 10 popular IPOs.",
        "macro_monitor": "Tracks macroeconomic indicators including Fed rates, inflation, GDP growth, unemployment, and consumer confidence. Assesses market-wide impact on trading.",
        "chief_strategist": "Orchestrates all agents, aggregates signals from multiple sources, and generates final trading predictions with confidence scores.",
    }
    return descriptions.get(agent_name, "Agent monitoring and analysis.")


def _get_agent_responsibilities(agent_name: str) -> list[str]:
    """Get responsibilities for an agent."""
    responsibilities = {
        "market_scanner": [
            "Monitor sector ETFs (XLK, XLF, XLV, XLE, XLY)",
            "Detect top gainers and losers",
            "Track most active stocks by volume",
            "Identify significant price movements",
            "Publish market data updates",
        ],
        "technical_analyst": [
            "Calculate RSI (Relative Strength Index)",
            "Compute MACD and signal line",
            "Analyze Bollinger Band positions",
            "Detect moving average crossovers",
            "Generate buy/sell signals",
        ],
        "sentiment_analyst": [
            "Analyze news article sentiment",
            "Process social media mentions",
            "Calculate sentiment scores",
            "Identify sentiment trends",
            "Generate sentiment-based signals",
        ],
        "ipo_tracker": [
            "Monitor IPO calendar",
            "Track upcoming IPOs",
            "Analyze recent IPO performance",
            "Detect new IPO announcements",
            "Calculate IPO returns",
            "Generate top 10 IPO reminders",
        ],
        "macro_monitor": [
            "Track Federal Reserve interest rates",
            "Monitor inflation (CPI) trends",
            "Analyze GDP growth data",
            "Track unemployment rates",
            "Assess consumer confidence",
            "Generate macro-based market outlook",
        ],
        "chief_strategist": [
            "Aggregate signals from all agents",
            "Calculate weighted prediction scores",
            "Determine confidence levels",
            "Set price targets and stop losses",
            "Generate final recommendations",
        ],
    }
    return responsibilities.get(agent_name, ["Monitor and analyze data"])
