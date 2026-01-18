"""Paper trading API routes."""

from fastapi import APIRouter, HTTPException

from broker_agents.models.schemas import (
    TradeRequestSchema,
    PortfolioSummarySchema,
    TransactionSchema,
    PositionSchema,
    TradingAccountSchema,
)
from broker_agents.services.trading_service import get_trading_service

router = APIRouter(prefix="/trading", tags=["trading"])


@router.get("/account")
async def get_account():
    """Get trading account status."""
    service = get_trading_service()
    return await service.get_account()


@router.get("/portfolio")
async def get_portfolio():
    """Get complete portfolio summary."""
    service = get_trading_service()
    return await service.get_portfolio_summary()


@router.get("/positions")
async def get_positions():
    """Get all current positions."""
    service = get_trading_service()
    return await service.get_positions()


@router.get("/transactions")
async def get_transactions(limit: int = 50):
    """Get recent transactions."""
    service = get_trading_service()
    return await service.get_transactions(limit=limit)


@router.post("/trade")
async def execute_trade(trade: TradeRequestSchema):
    """Execute a paper trade (buy or sell)."""
    service = get_trading_service()
    result = await service.execute_trade(
        symbol=trade.symbol.upper(),
        transaction_type=trade.transaction_type.value,
        quantity=trade.quantity,
        prediction_id=trade.prediction_id,
        trade_reason=trade.trade_reason,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Trade failed"))

    return result


@router.post("/buy")
async def buy_stock(symbol: str, quantity: int, prediction_id: int = None, reason: str = None):
    """Quick buy endpoint."""
    service = get_trading_service()
    result = await service.execute_trade(
        symbol=symbol.upper(),
        transaction_type="buy",
        quantity=quantity,
        prediction_id=prediction_id,
        trade_reason=reason,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Buy failed"))

    return result


@router.post("/sell")
async def sell_stock(symbol: str, quantity: int, prediction_id: int = None, reason: str = None):
    """Quick sell endpoint."""
    service = get_trading_service()
    result = await service.execute_trade(
        symbol=symbol.upper(),
        transaction_type="sell",
        quantity=quantity,
        prediction_id=prediction_id,
        trade_reason=reason,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Sell failed"))

    return result


@router.post("/reset")
async def reset_account():
    """Reset trading account to initial state."""
    service = get_trading_service()
    return await service.reset_account()


@router.get("/performance")
async def get_performance():
    """Get trading performance metrics."""
    service = get_trading_service()
    portfolio = await service.get_portfolio_summary()
    transactions = await service.get_transactions(limit=100)

    account = portfolio["account"]
    win_rate = (
        (account["winning_trades"] / account["total_trades"]) * 100
        if account["total_trades"] > 0 else 0
    )

    # Calculate average profit/loss per trade
    realized_trades = [t for t in transactions if t.get("realized_profit_loss") is not None]
    avg_profit = (
        sum(t["realized_profit_loss"] for t in realized_trades) / len(realized_trades)
        if realized_trades else 0
    )

    winning_trades = [t for t in realized_trades if t["realized_profit_loss"] > 0]
    losing_trades = [t for t in realized_trades if t["realized_profit_loss"] < 0]

    avg_win = sum(t["realized_profit_loss"] for t in winning_trades) / len(winning_trades) if winning_trades else 0
    avg_loss = sum(t["realized_profit_loss"] for t in losing_trades) / len(losing_trades) if losing_trades else 0

    return {
        "total_value": account["total_value"],
        "total_profit_loss": account["total_profit_loss"],
        "total_profit_loss_percent": account["total_profit_loss_percent"],
        "total_trades": account["total_trades"],
        "winning_trades": account["winning_trades"],
        "losing_trades": account["losing_trades"],
        "win_rate": round(win_rate, 2),
        "average_profit_per_trade": round(avg_profit, 2),
        "average_win": round(avg_win, 2),
        "average_loss": round(avg_loss, 2),
        "positions_count": portfolio["position_count"],
        "cash_available": account["cash_balance"],
    }
