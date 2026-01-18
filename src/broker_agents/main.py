"""Main entry point for the Broker Agents application."""

import asyncio
import signal
import sys

import structlog
import uvicorn

from broker_agents.config import get_settings
from broker_agents.core.event_bus import get_event_bus
from broker_agents.models.database import init_db

logger = structlog.get_logger()

# Global shutdown event
shutdown_event = asyncio.Event()


async def start_agents():
    """Start all trading agents."""
    from broker_agents.agents.chief_strategist import ChiefStrategistAgent
    from broker_agents.agents.ipo_tracker import IPOTrackerAgent
    from broker_agents.agents.market_scanner import MarketScannerAgent
    from broker_agents.agents.sentiment_analyst import SentimentAnalystAgent
    from broker_agents.agents.technical_analyst import TechnicalAnalystAgent
    from broker_agents.agents.macro_monitor import MacroMonitorAgent
    from broker_agents.api.routes.agents import register_agent

    event_bus = get_event_bus()

    # Create agents
    agents = [
        MarketScannerAgent(event_bus=event_bus),
        TechnicalAnalystAgent(event_bus=event_bus),
        SentimentAnalystAgent(event_bus=event_bus),
        IPOTrackerAgent(event_bus=event_bus),
        MacroMonitorAgent(event_bus=event_bus),
        ChiefStrategistAgent(event_bus=event_bus),
    ]

    # Start event bus
    await event_bus.start()

    # Start all agents and register with API
    for agent in agents:
        await agent.start()
        register_agent(agent)
        logger.info(f"Started agent: {agent.name}")

    return agents


async def stop_agents(agents):
    """Stop all agents gracefully."""
    from broker_agents.api.routes.agents import unregister_agent

    event_bus = get_event_bus()

    for agent in agents:
        await agent.stop()
        unregister_agent(agent.name)
        logger.info(f"Stopped agent: {agent.name}")

    await event_bus.stop()


def handle_shutdown(signum, frame):
    """Handle shutdown signals."""
    logger.info("Shutdown signal received")
    shutdown_event.set()


async def run_standalone():
    """Run agents in standalone mode (without API server)."""
    settings = get_settings()

    # Configure logging
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logger.info("Starting Broker Agents", mode="standalone")

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Start agents
    agents = await start_agents()

    # Wait for shutdown
    await shutdown_event.wait()

    # Stop agents
    await stop_agents(agents)

    logger.info("Broker Agents stopped")


async def run_with_api():
    """Run agents with API server."""
    from broker_agents.api.app import create_app

    settings = get_settings()

    # Configure logging
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logger.info("Starting Broker Agents", mode="api")

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Start agents
    agents = await start_agents()

    # Create and run API server
    app = create_app()

    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info" if settings.debug else "warning",
    )
    server = uvicorn.Server(config)

    # Run server
    try:
        await server.serve()
    finally:
        await stop_agents(agents)


def main():
    """Main entry point."""
    # Set up signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Check for command line arguments
    if len(sys.argv) > 1 and sys.argv[1] == "--standalone":
        asyncio.run(run_standalone())
    else:
        asyncio.run(run_with_api())


if __name__ == "__main__":
    main()
