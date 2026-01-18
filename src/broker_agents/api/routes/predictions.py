"""Prediction API routes."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from broker_agents.models.schemas import (
    PredictionSchema,
    RiskLevel,
    SignalDirection,
    Timeframe,
)

router = APIRouter(prefix="/predictions", tags=["predictions"])


class AddSymbolRequest(BaseModel):
    """Request to add a symbol for prediction."""
    symbol: str


def _get_chief_strategist():
    """Get the chief strategist agent instance."""
    # Import here to avoid circular imports
    from broker_agents.api.routes.agents import _agents

    # Get the running chief strategist instance
    agent = _agents.get("chief_strategist")
    if agent:
        return agent

    # Fallback: create a new instance (won't have predictions)
    from broker_agents.agents.chief_strategist import ChiefStrategistAgent
    from broker_agents.core.event_bus import get_event_bus

    return ChiefStrategistAgent(event_bus=get_event_bus())


@router.get("/", response_model=list[PredictionSchema])
async def list_predictions(
    timeframe: Optional[Timeframe] = None,
    direction: Optional[str] = None,
    min_confidence: float = Query(default=0.0, ge=0.0, le=1.0),
    limit: int = Query(default=50, le=100),
):
    """List current predictions with optional filters."""
    strategist = _get_chief_strategist()
    predictions = strategist.get_predictions()

    results = []
    for symbol, pred in predictions.items():
        # Apply filters
        if timeframe and pred.timeframe.value != timeframe.value:
            continue

        if direction:
            try:
                dir_enum = SignalDirection(direction.lower())
                if pred.direction.name.lower() != dir_enum.value:
                    continue
            except ValueError:
                pass

        if pred.confidence < min_confidence:
            continue

        results.append(
            PredictionSchema(
                id=hash(f"{symbol}_{pred.timestamp}") % 100000,
                symbol=symbol,
                direction=SignalDirection(pred.direction.name.lower()),
                confidence=pred.confidence,
                timeframe=Timeframe(pred.timeframe.value),
                risk_level=RiskLevel(pred.risk_level),
                summary=pred.summary,
                price_at_prediction=pred.price_at_prediction,
                price_target=pred.price_target,
                stop_loss=pred.stop_loss,
                created_at=pred.timestamp,
            )
        )

    # Sort by confidence descending
    results.sort(key=lambda x: x.confidence, reverse=True)

    return results[:limit]


@router.get("/top-picks", response_model=list[PredictionSchema])
async def get_top_picks(
    limit: int = Query(default=10, le=20),
    direction: Optional[str] = Query(
        default=None, description="Filter by direction (buy/sell)"
    ),
):
    """Get highest confidence predictions."""
    strategist = _get_chief_strategist()
    predictions = strategist.get_top_predictions(limit=limit * 2)

    results = []
    for pred in predictions:
        # Filter by direction if specified
        if direction:
            if direction.lower() in ["buy", "strong_buy"]:
                if pred.direction.value <= 0:
                    continue
            elif direction.lower() in ["sell", "strong_sell"]:
                if pred.direction.value >= 0:
                    continue

        results.append(
            PredictionSchema(
                id=hash(f"{pred.symbol}_{pred.timestamp}") % 100000,
                symbol=pred.symbol,
                direction=SignalDirection(pred.direction.name.lower()),
                confidence=pred.confidence,
                timeframe=Timeframe(pred.timeframe.value),
                risk_level=RiskLevel(pred.risk_level),
                summary=pred.summary,
                price_at_prediction=pred.price_at_prediction,
                price_target=pred.price_target,
                stop_loss=pred.stop_loss,
                created_at=pred.timestamp,
            )
        )

        if len(results) >= limit:
            break

    return results


@router.get("/{symbol}", response_model=PredictionSchema)
async def get_prediction(symbol: str):
    """Get prediction for a specific symbol."""
    strategist = _get_chief_strategist()
    pred = strategist.get_prediction(symbol.upper())

    if not pred:
        raise HTTPException(
            status_code=404, detail=f"No prediction found for {symbol}"
        )

    return PredictionSchema(
        id=hash(f"{pred.symbol}_{pred.timestamp}") % 100000,
        symbol=pred.symbol,
        direction=SignalDirection(pred.direction.name.lower()),
        confidence=pred.confidence,
        timeframe=Timeframe(pred.timeframe.value),
        risk_level=RiskLevel(pred.risk_level),
        summary=pred.summary,
        price_at_prediction=pred.price_at_prediction,
        price_target=pred.price_target,
        stop_loss=pred.stop_loss,
        created_at=pred.timestamp,
    )


@router.get("/{symbol}/signals")
async def get_prediction_signals(symbol: str):
    """Get supporting signals for a prediction."""
    strategist = _get_chief_strategist()
    pred = strategist.get_prediction(symbol.upper())

    if not pred:
        raise HTTPException(
            status_code=404, detail=f"No prediction found for {symbol}"
        )

    return {
        "symbol": pred.symbol,
        "prediction_direction": pred.direction.name,
        "confidence": pred.confidence,
        "signals": [s.to_dict() for s in pred.supporting_signals],
        "signal_count": len(pred.supporting_signals),
    }


@router.post("/add-symbol")
async def add_symbol_for_prediction(request: AddSymbolRequest):
    """Add a symbol to be tracked and analyzed for predictions."""
    from broker_agents.api.routes.agents import _agents
    from broker_agents.core.event_bus import EventType, get_event_bus

    symbol = request.symbol.upper().strip()

    if not symbol or len(symbol) > 10:
        raise HTTPException(status_code=400, detail="Invalid symbol")

    event_bus = get_event_bus()

    # Add to technical analyst's watchlist if available
    technical_analyst = _agents.get("technical_analyst")
    if technical_analyst and hasattr(technical_analyst, "watchlist"):
        if symbol not in technical_analyst.watchlist:
            technical_analyst.watchlist.append(symbol)

    # Add to sentiment analyst's watchlist if available
    sentiment_analyst = _agents.get("sentiment_analyst")
    if sentiment_analyst and hasattr(sentiment_analyst, "watchlist"):
        if symbol not in sentiment_analyst.watchlist:
            sentiment_analyst.watchlist.append(symbol)

    # Publish market data update event to trigger analysis
    from broker_agents.core.event_bus import Event

    await event_bus.publish(
        Event(
            event_type=EventType.MARKET_DATA_UPDATE,
            source_agent="api",
            payload={"symbol": symbol, "requested": True},
        )
    )

    return {
        "success": True,
        "symbol": symbol,
        "message": f"Symbol {symbol} added for prediction tracking. Analysis will begin shortly.",
    }


@router.get("/tracked-symbols")
async def get_tracked_symbols():
    """Get list of symbols currently being tracked for predictions."""
    from broker_agents.api.routes.agents import _agents
    from broker_agents.config import get_settings

    settings = get_settings()
    symbols = set(settings.default_watchlist)

    # Add symbols from technical analyst
    technical_analyst = _agents.get("technical_analyst")
    if technical_analyst and hasattr(technical_analyst, "watchlist"):
        symbols.update(technical_analyst.watchlist)

    # Add symbols from sentiment analyst
    sentiment_analyst = _agents.get("sentiment_analyst")
    if sentiment_analyst and hasattr(sentiment_analyst, "watchlist"):
        symbols.update(sentiment_analyst.watchlist)

    # Get current predictions
    strategist = _agents.get("chief_strategist")
    predictions = {}
    if strategist:
        predictions = {s: True for s in strategist.get_predictions().keys()}

    return {
        "symbols": sorted(list(symbols)),
        "with_predictions": sorted(list(predictions.keys())),
        "total": len(symbols),
    }
