"""SQLAlchemy database models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Index,
)
from sqlalchemy.ext.asyncio import AsyncAttrs, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from broker_agents.config import get_settings


class Base(AsyncAttrs, DeclarativeBase):
    """Base class for all models."""

    pass


class Stock(Base):
    """Stock entity."""

    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    sector: Mapped[Optional[str]] = mapped_column(String(100))
    industry: Mapped[Optional[str]] = mapped_column(String(100))
    market_cap: Mapped[Optional[float]] = mapped_column(Float)
    exchange: Mapped[Optional[str]] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, onupdate=datetime.utcnow
    )

    # Relationships
    prices: Mapped[list["StockPrice"]] = relationship(back_populates="stock")
    predictions: Mapped[list["PredictionRecord"]] = relationship(back_populates="stock")
    sentiments: Mapped[list["SentimentRecord"]] = relationship(back_populates="stock")


class StockPrice(Base):
    """Historical stock price data."""

    __tablename__ = "stock_prices"
    __table_args__ = (
        Index("ix_stock_prices_symbol_timestamp", "stock_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[int] = mapped_column(Integer)
    adjusted_close: Mapped[Optional[float]] = mapped_column(Float)

    # Relationships
    stock: Mapped["Stock"] = relationship(back_populates="prices")


class PredictionRecord(Base):
    """Prediction records for tracking and accuracy analysis."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    direction: Mapped[str] = mapped_column(String(20))  # strong_buy, buy, neutral, sell, strong_sell
    confidence: Mapped[float] = mapped_column(Float)
    timeframe: Mapped[str] = mapped_column(String(20))  # short_term, medium_term
    price_at_prediction: Mapped[float] = mapped_column(Float)
    price_target: Mapped[Optional[float]] = mapped_column(Float)
    stop_loss: Mapped[Optional[float]] = mapped_column(Float)
    supporting_signals: Mapped[dict] = mapped_column(JSON)
    risk_level: Mapped[str] = mapped_column(String(20))  # low, medium, high
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Outcome tracking
    outcome: Mapped[Optional[str]] = mapped_column(String(20))  # correct, incorrect, pending
    outcome_price: Mapped[Optional[float]] = mapped_column(Float)
    outcome_date: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # Relationships
    stock: Mapped["Stock"] = relationship(back_populates="predictions")


class SentimentRecord(Base):
    """Sentiment analysis records."""

    __tablename__ = "sentiment_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"))
    source: Mapped[str] = mapped_column(String(100))  # news, social, analyst
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    title: Mapped[Optional[str]] = mapped_column(String(500))
    text: Mapped[str] = mapped_column(Text)
    positive_score: Mapped[float] = mapped_column(Float)
    negative_score: Mapped[float] = mapped_column(Float)
    neutral_score: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    stock: Mapped["Stock"] = relationship(back_populates="sentiments")


class IPORecord(Base):
    """IPO tracking records."""

    __tablename__ = "ipo_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), index=True)
    company_name: Mapped[str] = mapped_column(String(255))
    exchange: Mapped[Optional[str]] = mapped_column(String(20))
    ipo_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    price_range_low: Mapped[Optional[float]] = mapped_column(Float)
    price_range_high: Mapped[Optional[float]] = mapped_column(Float)
    offer_price: Mapped[Optional[float]] = mapped_column(Float)
    shares_offered: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(50))  # upcoming, priced, trading, withdrawn
    sector: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, onupdate=datetime.utcnow
    )


class CacheEntry(Base):
    """Cache entries for data persistence."""

    __tablename__ = "cache_entries"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)
    data_type: Mapped[str] = mapped_column(String(50))
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentLog(Base):
    """Agent activity logs."""

    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(100), index=True)
    event_type: Mapped[str] = mapped_column(String(50))
    level: Mapped[str] = mapped_column(String(20))  # info, warning, error
    message: Mapped[str] = mapped_column(Text)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TradingAccount(Base):
    """Paper trading account."""

    __tablename__ = "trading_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), default="Default Account")
    initial_balance: Mapped[float] = mapped_column(Float, default=100000.0)  # $100k starting
    cash_balance: Mapped[float] = mapped_column(Float, default=100000.0)
    total_value: Mapped[float] = mapped_column(Float, default=100000.0)
    total_profit_loss: Mapped[float] = mapped_column(Float, default=0.0)
    total_profit_loss_percent: Mapped[float] = mapped_column(Float, default=0.0)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0)
    losing_trades: Mapped[int] = mapped_column(Integer, default=0)
    total_trades: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, onupdate=datetime.utcnow)

    # Relationships
    positions: Mapped[list["Position"]] = relationship(back_populates="account")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="account")


class Position(Base):
    """Current stock positions in portfolio."""

    __tablename__ = "positions"
    __table_args__ = (
        Index("ix_positions_account_symbol", "account_id", "symbol"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("trading_accounts.id"))
    symbol: Mapped[str] = mapped_column(String(10), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    average_cost: Mapped[float] = mapped_column(Float)
    current_price: Mapped[float] = mapped_column(Float)
    market_value: Mapped[float] = mapped_column(Float)
    unrealized_profit_loss: Mapped[float] = mapped_column(Float, default=0.0)
    unrealized_profit_loss_percent: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, onupdate=datetime.utcnow)

    # Relationships
    account: Mapped["TradingAccount"] = relationship(back_populates="positions")


class Transaction(Base):
    """Trading transaction log."""

    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_account_created", "account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("trading_accounts.id"))
    symbol: Mapped[str] = mapped_column(String(10), index=True)
    transaction_type: Mapped[str] = mapped_column(String(20))  # buy, sell
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)
    total_amount: Mapped[float] = mapped_column(Float)
    commission: Mapped[float] = mapped_column(Float, default=0.0)

    # Trade context - for learning/analysis
    prediction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("predictions.id"))
    prediction_direction: Mapped[Optional[str]] = mapped_column(String(20))
    prediction_confidence: Mapped[Optional[float]] = mapped_column(Float)
    trade_reason: Mapped[Optional[str]] = mapped_column(Text)

    # Profit/Loss for sell transactions
    realized_profit_loss: Mapped[Optional[float]] = mapped_column(Float)
    realized_profit_loss_percent: Mapped[Optional[float]] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    account: Mapped["TradingAccount"] = relationship(back_populates="transactions")
    prediction: Mapped[Optional["PredictionRecord"]] = relationship()


class IPOReminder(Base):
    """IPO reminders for popular/tracked IPOs."""

    __tablename__ = "ipo_reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), index=True)
    company_name: Mapped[str] = mapped_column(String(255))
    ipo_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    expected_price_low: Mapped[Optional[float]] = mapped_column(Float)
    expected_price_high: Mapped[Optional[float]] = mapped_column(Float)
    popularity_score: Mapped[float] = mapped_column(Float, default=0.0)  # Based on news mentions, etc.
    reminder_sent: Mapped[bool] = mapped_column(default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MacroEconomicData(Base):
    """Macroeconomic indicator data."""

    __tablename__ = "macro_economic_data"

    id: Mapped[int] = mapped_column(primary_key=True)
    indicator_name: Mapped[str] = mapped_column(String(100), index=True)  # fed_rate, inflation, gdp, unemployment
    value: Mapped[float] = mapped_column(Float)
    previous_value: Mapped[Optional[float]] = mapped_column(Float)
    change: Mapped[Optional[float]] = mapped_column(Float)
    change_percent: Mapped[Optional[float]] = mapped_column(Float)
    period: Mapped[str] = mapped_column(String(50))  # e.g., "2024-Q4", "2024-12"
    source: Mapped[str] = mapped_column(String(100))
    impact_assessment: Mapped[Optional[str]] = mapped_column(String(50))  # bullish, bearish, neutral
    notes: Mapped[Optional[str]] = mapped_column(Text)
    data_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Database engine and session factory
_engine = None
_session_factory = None


async def get_engine():
    """Get or create async database engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
        )
    return _engine


async def get_session_factory():
    """Get or create async session factory."""
    global _session_factory
    if _session_factory is None:
        engine = await get_engine()
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


async def init_db():
    """Initialize the database (create tables)."""
    engine = await get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session():
    """Get a database session."""
    factory = await get_session_factory()
    async with factory() as session:
        yield session
