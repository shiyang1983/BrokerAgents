"""Pydantic schemas for API serialization."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class SignalDirection(str, Enum):
    """Direction of trading signal."""

    STRONG_BUY = "strong_buy"
    BUY = "buy"
    NEUTRAL = "neutral"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


class RiskLevel(str, Enum):
    """Risk level classification."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Timeframe(str, Enum):
    """Prediction timeframe."""

    SHORT_TERM = "short_term"
    MEDIUM_TERM = "medium_term"


# Stock schemas
class StockBase(BaseModel):
    """Base stock schema."""

    symbol: str
    name: str
    sector: Optional[str] = None
    industry: Optional[str] = None


class StockCreate(StockBase):
    """Schema for creating a stock."""

    pass


class StockSchema(StockBase):
    """Schema for stock response."""

    id: int
    market_cap: Optional[float] = None
    exchange: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class StockDetailSchema(StockSchema):
    """Detailed stock schema with latest price."""

    latest_price: Optional[float] = None
    price_change: Optional[float] = None
    price_change_percent: Optional[float] = None
    volume: Optional[int] = None


# Price schemas
class OHLCVSchema(BaseModel):
    """OHLCV price data schema."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    adjusted_close: Optional[float] = None

    class Config:
        from_attributes = True


# Signal schemas
class SignalSchema(BaseModel):
    """Trading signal schema."""

    symbol: str
    direction: SignalDirection
    strength: float = Field(ge=0.0, le=1.0)
    timeframe: Timeframe
    source_agent: str
    indicators: dict[str, Any]
    explanation: str
    timestamp: datetime


# Prediction schemas
class PredictionBase(BaseModel):
    """Base prediction schema."""

    symbol: str
    direction: SignalDirection
    confidence: float = Field(ge=0.0, le=1.0)
    timeframe: Timeframe
    risk_level: RiskLevel
    summary: str


class PredictionSchema(PredictionBase):
    """Prediction response schema."""

    id: int
    price_at_prediction: float
    price_target: Optional[float] = None
    stop_loss: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PredictionDetailSchema(PredictionSchema):
    """Detailed prediction with supporting signals."""

    supporting_signals: list[SignalSchema]
    stock: StockSchema


class PredictionCreateSchema(PredictionBase):
    """Schema for creating a prediction."""

    price_at_prediction: float
    price_target: Optional[float] = None
    stop_loss: Optional[float] = None
    supporting_signals: list[dict[str, Any]]


# Sentiment schemas
class SentimentSchema(BaseModel):
    """Sentiment analysis schema."""

    symbol: str
    source: str
    title: Optional[str] = None
    positive_score: float
    negative_score: float
    neutral_score: float
    created_at: datetime

    class Config:
        from_attributes = True


class AggregateSentimentSchema(BaseModel):
    """Aggregated sentiment for a symbol."""

    symbol: str
    average_positive: float
    average_negative: float
    average_neutral: float
    sentiment_trend: str  # improving, declining, stable
    sample_count: int
    latest_timestamp: datetime


# IPO schemas
class IPOSchema(BaseModel):
    """IPO record schema."""

    symbol: str
    company_name: str
    exchange: Optional[str] = None
    ipo_date: datetime
    price_range_low: Optional[float] = None
    price_range_high: Optional[float] = None
    offer_price: Optional[float] = None
    shares_offered: Optional[int] = None
    status: str
    sector: Optional[str] = None

    class Config:
        from_attributes = True


# Technical indicator schemas
class TechnicalIndicatorsSchema(BaseModel):
    """Technical indicators schema."""

    symbol: str
    timestamp: datetime
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    atr: Optional[float] = None
    adx: Optional[float] = None
    volume_sma: Optional[float] = None


# Agent schemas
class AgentStatusSchema(BaseModel):
    """Agent status schema."""

    name: str
    status: str
    last_run: Optional[datetime] = None
    run_count: int
    error_count: int
    subscriptions: list[str]


class AllAgentsStatusSchema(BaseModel):
    """Status of all agents."""

    agents: list[AgentStatusSchema]
    event_bus_queue_size: int
    is_running: bool


# Event schemas
class EventSchema(BaseModel):
    """Event schema for history."""

    event_type: str
    source_agent: str
    payload: dict[str, Any]
    timestamp: datetime
    correlation_id: str
    priority: int


# Top movers schema
class TopMoverSchema(BaseModel):
    """Top mover stock schema."""

    symbol: str
    name: str
    price: float
    change: float
    change_percent: float
    volume: int
    market_cap: Optional[float] = None
    sector: Optional[str] = None


class TopMoversResponseSchema(BaseModel):
    """Top movers response."""

    gainers: list[TopMoverSchema]
    losers: list[TopMoverSchema]
    most_active: list[TopMoverSchema]
    timestamp: datetime


# Paper Trading schemas
class TransactionType(str, Enum):
    """Transaction type."""
    BUY = "buy"
    SELL = "sell"


class TradingAccountSchema(BaseModel):
    """Trading account schema."""

    id: int
    name: str
    initial_balance: float
    cash_balance: float
    total_value: float
    total_profit_loss: float
    total_profit_loss_percent: float
    winning_trades: int
    losing_trades: int
    total_trades: int
    created_at: datetime

    class Config:
        from_attributes = True


class PositionSchema(BaseModel):
    """Position schema."""

    id: int
    symbol: str
    quantity: int
    average_cost: float
    current_price: float
    market_value: float
    unrealized_profit_loss: float
    unrealized_profit_loss_percent: float
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionSchema(BaseModel):
    """Transaction schema."""

    id: int
    symbol: str
    transaction_type: str
    quantity: int
    price: float
    total_amount: float
    commission: float
    prediction_id: Optional[int] = None
    prediction_direction: Optional[str] = None
    prediction_confidence: Optional[float] = None
    trade_reason: Optional[str] = None
    realized_profit_loss: Optional[float] = None
    realized_profit_loss_percent: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TradeRequestSchema(BaseModel):
    """Trade request schema."""

    symbol: str
    transaction_type: TransactionType
    quantity: int
    prediction_id: Optional[int] = None
    trade_reason: Optional[str] = None


class PortfolioSummarySchema(BaseModel):
    """Portfolio summary schema."""

    account: TradingAccountSchema
    positions: list[PositionSchema]
    position_count: int
    total_invested: float
    total_market_value: float


# IPO Reminder schemas
class IPOReminderSchema(BaseModel):
    """IPO reminder schema."""

    id: int
    symbol: str
    company_name: str
    ipo_date: datetime
    expected_price_low: Optional[float] = None
    expected_price_high: Optional[float] = None
    popularity_score: float
    reminder_sent: bool
    notes: Optional[str] = None
    days_until_ipo: Optional[int] = None

    class Config:
        from_attributes = True


class TopIPOsResponseSchema(BaseModel):
    """Top IPOs response."""

    upcoming_ipos: list[IPOReminderSchema]
    total_count: int
    timestamp: datetime


# Macroeconomic schemas
class MacroIndicatorSchema(BaseModel):
    """Macroeconomic indicator schema."""

    id: int
    indicator_name: str
    value: float
    previous_value: Optional[float] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None
    period: str
    source: str
    impact_assessment: Optional[str] = None
    notes: Optional[str] = None
    data_date: datetime

    class Config:
        from_attributes = True


class MacroSummarySchema(BaseModel):
    """Macroeconomic summary schema."""

    fed_rate: Optional[MacroIndicatorSchema] = None
    inflation: Optional[MacroIndicatorSchema] = None
    gdp_growth: Optional[MacroIndicatorSchema] = None
    unemployment: Optional[MacroIndicatorSchema] = None
    consumer_confidence: Optional[MacroIndicatorSchema] = None
    market_outlook: str  # bullish, bearish, neutral
    last_updated: datetime
