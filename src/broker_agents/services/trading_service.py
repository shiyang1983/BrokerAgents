"""Paper trading service for simulated trading with gaming money."""

from datetime import datetime
from typing import Optional

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from broker_agents.data.sources.yfinance_source import get_yfinance_source
from broker_agents.models.database import (
    Position,
    TradingAccount,
    Transaction,
    PredictionRecord,
    get_session_factory,
)

logger = structlog.get_logger()


class TradingService:
    """Service for paper trading operations."""

    def __init__(self):
        self.data_source = get_yfinance_source()
        self._account: Optional[TradingAccount] = None

    async def get_or_create_account(self, session: AsyncSession) -> TradingAccount:
        """Get or create the default trading account."""
        result = await session.execute(
            select(TradingAccount).where(TradingAccount.name == "Default Account").limit(1)
        )
        account = result.scalar_one_or_none()

        if not account:
            account = TradingAccount(
                name="Default Account",
                initial_balance=100000.0,
                cash_balance=100000.0,
                total_value=100000.0,
            )
            session.add(account)
            await session.commit()
            await session.refresh(account)
            logger.info("Created new trading account", account_id=account.id)

        return account

    async def get_account(self) -> dict:
        """Get current account status."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)
            await self._update_portfolio_values(session, account)

            return {
                "id": account.id,
                "name": account.name,
                "initial_balance": account.initial_balance,
                "cash_balance": account.cash_balance,
                "total_value": account.total_value,
                "total_profit_loss": account.total_profit_loss,
                "total_profit_loss_percent": account.total_profit_loss_percent,
                "winning_trades": account.winning_trades,
                "losing_trades": account.losing_trades,
                "total_trades": account.total_trades,
                "created_at": account.created_at.isoformat(),
            }

    async def get_positions(self) -> list[dict]:
        """Get all current positions."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)

            result = await session.execute(
                select(Position).where(Position.account_id == account.id)
            )
            positions = result.scalars().all()

            # Update current prices
            position_list = []
            for pos in positions:
                try:
                    quote = await self.data_source.get_quote(pos.symbol)
                    if quote:
                        pos.current_price = quote.price
                        pos.market_value = pos.quantity * quote.price
                        pos.unrealized_profit_loss = pos.market_value - (pos.quantity * pos.average_cost)
                        pos.unrealized_profit_loss_percent = (
                            (pos.unrealized_profit_loss / (pos.quantity * pos.average_cost)) * 100
                            if pos.average_cost > 0 else 0
                        )
                except Exception as e:
                    logger.warning("Failed to get quote for position", symbol=pos.symbol, error=str(e))

                position_list.append({
                    "id": pos.id,
                    "symbol": pos.symbol,
                    "quantity": pos.quantity,
                    "average_cost": pos.average_cost,
                    "current_price": pos.current_price,
                    "market_value": pos.market_value,
                    "unrealized_profit_loss": pos.unrealized_profit_loss,
                    "unrealized_profit_loss_percent": pos.unrealized_profit_loss_percent,
                    "created_at": pos.created_at.isoformat(),
                })

            await session.commit()
            return position_list

    async def get_transactions(self, limit: int = 50) -> list[dict]:
        """Get recent transactions."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)

            result = await session.execute(
                select(Transaction)
                .where(Transaction.account_id == account.id)
                .order_by(Transaction.created_at.desc())
                .limit(limit)
            )
            transactions = result.scalars().all()

            return [
                {
                    "id": t.id,
                    "symbol": t.symbol,
                    "transaction_type": t.transaction_type,
                    "quantity": t.quantity,
                    "price": t.price,
                    "total_amount": t.total_amount,
                    "commission": t.commission,
                    "prediction_id": t.prediction_id,
                    "prediction_direction": t.prediction_direction,
                    "prediction_confidence": t.prediction_confidence,
                    "trade_reason": t.trade_reason,
                    "realized_profit_loss": t.realized_profit_loss,
                    "realized_profit_loss_percent": t.realized_profit_loss_percent,
                    "created_at": t.created_at.isoformat(),
                }
                for t in transactions
            ]

    async def execute_trade(
        self,
        symbol: str,
        transaction_type: str,
        quantity: int,
        prediction_id: Optional[int] = None,
        trade_reason: Optional[str] = None,
    ) -> dict:
        """Execute a paper trade."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)

            # Get current price
            try:
                quote = await self.data_source.get_quote(symbol)
                if not quote:
                    return {"success": False, "error": f"Could not get quote for {symbol}"}
                current_price = quote.price
            except Exception as e:
                return {"success": False, "error": f"Failed to get quote: {str(e)}"}

            total_amount = current_price * quantity

            # Get prediction info if provided
            prediction_direction = None
            prediction_confidence = None
            if prediction_id:
                pred_result = await session.execute(
                    select(PredictionRecord).where(PredictionRecord.id == prediction_id)
                )
                prediction = pred_result.scalar_one_or_none()
                if prediction:
                    prediction_direction = prediction.direction
                    prediction_confidence = prediction.confidence

            if transaction_type == "buy":
                # Check if we have enough cash
                if total_amount > account.cash_balance:
                    return {
                        "success": False,
                        "error": f"Insufficient funds. Need ${total_amount:.2f}, have ${account.cash_balance:.2f}"
                    }

                # Update or create position
                result = await session.execute(
                    select(Position).where(
                        Position.account_id == account.id,
                        Position.symbol == symbol
                    )
                )
                position = result.scalar_one_or_none()

                if position:
                    # Update existing position (average cost)
                    total_cost = (position.quantity * position.average_cost) + total_amount
                    new_quantity = position.quantity + quantity
                    position.average_cost = total_cost / new_quantity
                    position.quantity = new_quantity
                    position.current_price = current_price
                    position.market_value = new_quantity * current_price
                else:
                    # Create new position
                    position = Position(
                        account_id=account.id,
                        symbol=symbol,
                        quantity=quantity,
                        average_cost=current_price,
                        current_price=current_price,
                        market_value=total_amount,
                    )
                    session.add(position)

                # Deduct from cash
                account.cash_balance -= total_amount

                # Create transaction
                transaction = Transaction(
                    account_id=account.id,
                    symbol=symbol,
                    transaction_type="buy",
                    quantity=quantity,
                    price=current_price,
                    total_amount=total_amount,
                    commission=0.0,
                    prediction_id=prediction_id,
                    prediction_direction=prediction_direction,
                    prediction_confidence=prediction_confidence,
                    trade_reason=trade_reason,
                )
                session.add(transaction)
                account.total_trades += 1

                await session.commit()

                logger.info(
                    "Buy trade executed",
                    symbol=symbol,
                    quantity=quantity,
                    price=current_price,
                    total=total_amount,
                )

                return {
                    "success": True,
                    "transaction_type": "buy",
                    "symbol": symbol,
                    "quantity": quantity,
                    "price": current_price,
                    "total_amount": total_amount,
                    "cash_balance": account.cash_balance,
                }

            elif transaction_type == "sell":
                # Get position
                result = await session.execute(
                    select(Position).where(
                        Position.account_id == account.id,
                        Position.symbol == symbol
                    )
                )
                position = result.scalar_one_or_none()

                if not position:
                    return {"success": False, "error": f"No position in {symbol}"}

                if quantity > position.quantity:
                    return {
                        "success": False,
                        "error": f"Insufficient shares. Have {position.quantity}, trying to sell {quantity}"
                    }

                # Calculate profit/loss
                cost_basis = position.average_cost * quantity
                realized_pl = total_amount - cost_basis
                realized_pl_percent = (realized_pl / cost_basis) * 100 if cost_basis > 0 else 0

                # Update position
                position.quantity -= quantity
                if position.quantity == 0:
                    await session.delete(position)
                else:
                    position.market_value = position.quantity * current_price

                # Add to cash
                account.cash_balance += total_amount

                # Update account stats
                account.total_profit_loss += realized_pl
                if realized_pl > 0:
                    account.winning_trades += 1
                else:
                    account.losing_trades += 1
                account.total_trades += 1

                # Create transaction
                transaction = Transaction(
                    account_id=account.id,
                    symbol=symbol,
                    transaction_type="sell",
                    quantity=quantity,
                    price=current_price,
                    total_amount=total_amount,
                    commission=0.0,
                    prediction_id=prediction_id,
                    prediction_direction=prediction_direction,
                    prediction_confidence=prediction_confidence,
                    trade_reason=trade_reason,
                    realized_profit_loss=realized_pl,
                    realized_profit_loss_percent=realized_pl_percent,
                )
                session.add(transaction)

                await session.commit()

                logger.info(
                    "Sell trade executed",
                    symbol=symbol,
                    quantity=quantity,
                    price=current_price,
                    total=total_amount,
                    profit_loss=realized_pl,
                )

                return {
                    "success": True,
                    "transaction_type": "sell",
                    "symbol": symbol,
                    "quantity": quantity,
                    "price": current_price,
                    "total_amount": total_amount,
                    "realized_profit_loss": realized_pl,
                    "realized_profit_loss_percent": realized_pl_percent,
                    "cash_balance": account.cash_balance,
                }

            else:
                return {"success": False, "error": f"Invalid transaction type: {transaction_type}"}

    async def _update_portfolio_values(self, session: AsyncSession, account: TradingAccount):
        """Update portfolio total values."""
        result = await session.execute(
            select(Position).where(Position.account_id == account.id)
        )
        positions = result.scalars().all()

        total_market_value = 0.0
        for pos in positions:
            try:
                quote = await self.data_source.get_quote(pos.symbol)
                if quote:
                    pos.current_price = quote.price
                    pos.market_value = pos.quantity * quote.price
                    pos.unrealized_profit_loss = pos.market_value - (pos.quantity * pos.average_cost)
                    pos.unrealized_profit_loss_percent = (
                        (pos.unrealized_profit_loss / (pos.quantity * pos.average_cost)) * 100
                        if pos.average_cost > 0 else 0
                    )
                total_market_value += pos.market_value
            except Exception:
                total_market_value += pos.market_value

        account.total_value = account.cash_balance + total_market_value
        account.total_profit_loss_percent = (
            ((account.total_value - account.initial_balance) / account.initial_balance) * 100
            if account.initial_balance > 0 else 0
        )

        await session.commit()

    async def get_portfolio_summary(self) -> dict:
        """Get complete portfolio summary."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)
            await self._update_portfolio_values(session, account)

            positions = await self.get_positions()

            total_invested = sum(p["quantity"] * p["average_cost"] for p in positions)
            total_market_value = sum(p["market_value"] for p in positions)

            return {
                "account": {
                    "id": account.id,
                    "name": account.name,
                    "initial_balance": account.initial_balance,
                    "cash_balance": account.cash_balance,
                    "total_value": account.total_value,
                    "total_profit_loss": account.total_profit_loss,
                    "total_profit_loss_percent": account.total_profit_loss_percent,
                    "winning_trades": account.winning_trades,
                    "losing_trades": account.losing_trades,
                    "total_trades": account.total_trades,
                    "created_at": account.created_at.isoformat(),
                },
                "positions": positions,
                "position_count": len(positions),
                "total_invested": total_invested,
                "total_market_value": total_market_value,
            }

    async def reset_account(self) -> dict:
        """Reset the trading account to initial state."""
        factory = await get_session_factory()
        async with factory() as session:
            account = await self.get_or_create_account(session)

            # Delete all positions
            await session.execute(
                Position.__table__.delete().where(Position.account_id == account.id)
            )

            # Reset account values
            account.cash_balance = account.initial_balance
            account.total_value = account.initial_balance
            account.total_profit_loss = 0.0
            account.total_profit_loss_percent = 0.0
            account.winning_trades = 0
            account.losing_trades = 0
            account.total_trades = 0

            await session.commit()

            logger.info("Trading account reset", account_id=account.id)

            return {"success": True, "message": "Account reset to initial state"}


# Singleton instance
_trading_service: Optional[TradingService] = None


def get_trading_service() -> TradingService:
    """Get the trading service singleton."""
    global _trading_service
    if _trading_service is None:
        _trading_service = TradingService()
    return _trading_service
