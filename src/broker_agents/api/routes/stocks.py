"""Stock data API routes."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from broker_agents.analysis.technical.indicators import (
    calculate_indicators,
    get_latest_indicators,
)
from broker_agents.data.sources.yfinance_source import get_yfinance_source
from broker_agents.models.schemas import (
    OHLCVSchema,
    StockDetailSchema,
    StockSchema,
    TechnicalIndicatorsSchema,
    TopMoversResponseSchema,
)

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("/", response_model=list[StockSchema])
async def list_stocks(
    symbols: Optional[str] = Query(
        None, description="Comma-separated list of symbols"
    ),
):
    """List stocks with optional symbol filter."""
    from broker_agents.config import get_settings

    settings = get_settings()
    yf = get_yfinance_source()

    # Use provided symbols or default watchlist
    if symbols:
        symbol_list = [s.strip().upper() for s in symbols.split(",")]
    else:
        symbol_list = settings.default_watchlist

    stocks = []
    for symbol in symbol_list:
        try:
            info = await yf.get_company_info(symbol)
            stocks.append(
                StockSchema(
                    id=hash(symbol) % 10000,
                    symbol=symbol,
                    name=info.name,
                    sector=info.sector,
                    industry=info.industry,
                    market_cap=info.market_cap,
                    exchange=info.exchange,
                    created_at=datetime.now(),
                )
            )
        except Exception:
            continue

    return stocks


@router.get("/ipos/top")
async def get_top_ipos(limit: int = Query(default=10, le=20)):
    """Get top upcoming IPOs by popularity score."""
    from broker_agents.api.routes.agents import _agents

    ipo_tracker = _agents.get("ipo_tracker")
    if ipo_tracker:
        top_ipos = ipo_tracker.get_top_ipos(limit=limit)
    else:
        top_ipos = []

    return {
        "ipos": top_ipos,
        "total_count": len(top_ipos),
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/ipos/calendar")
async def get_ipo_calendar(
    days_ahead: int = Query(default=30, ge=1, le=90),
    limit: int = Query(default=10, le=50),
):
    """
    Get IPO calendar for the next N days with most popular startups.

    Returns upcoming IPOs sorted by popularity score.
    """
    from datetime import timedelta
    from broker_agents.data.sources.finnhub_source import get_finnhub_source

    finnhub = get_finnhub_source()

    now = datetime.now()
    future = now + timedelta(days=days_ahead)

    # Fetch IPO calendar
    ipos = await finnhub.get_ipo_calendar(from_date=now, to_date=future)

    # Calculate popularity scores for each IPO
    scored_ipos = []
    for ipo in ipos:
        if not ipo.get("symbol"):
            continue

        # Calculate popularity score
        score = 0.0

        # Factor 1: Price range (higher = larger company)
        price_high = ipo.get("price_range_high") or 0
        if price_high > 50:
            score += 30
        elif price_high > 25:
            score += 20
        elif price_high > 10:
            score += 10

        # Factor 2: Shares offered (more = larger IPO)
        shares = ipo.get("shares_offered") or 0
        if shares > 50_000_000:
            score += 30
        elif shares > 20_000_000:
            score += 20
        elif shares > 5_000_000:
            score += 10

        # Factor 3: Days until IPO (closer = more urgent)
        ipo_date_str = ipo.get("ipo_date")
        days_until = None
        if ipo_date_str:
            try:
                ipo_date = datetime.strptime(ipo_date_str, "%Y-%m-%d")
                days_until = (ipo_date - now).days
                if days_until <= 3:
                    score += 40
                elif days_until <= 7:
                    score += 25
                elif days_until <= 14:
                    score += 15
            except ValueError:
                pass

        # Factor 4: Exchange (major exchanges get bonus)
        exchange = (ipo.get("exchange") or "").upper()
        if exchange in ("NYSE", "NASDAQ"):
            score += 20
        elif exchange in ("AMEX", "ARCA"):
            score += 10

        # Estimate valuation
        valuation = None
        if price_high and shares:
            valuation = price_high * shares

        scored_ipos.append({
            **ipo,
            "popularity_score": score,
            "days_until_ipo": days_until,
            "estimated_valuation": valuation,
        })

    # Sort by popularity score
    scored_ipos.sort(key=lambda x: x.get("popularity_score", 0), reverse=True)

    # Limit results
    top_ipos = scored_ipos[:limit]

    # Determine data source
    data_source = "none"
    if top_ipos:
        data_source = top_ipos[0].get("source", "unknown")

    return {
        "ipos": top_ipos,
        "total_count": len(scored_ipos),
        "days_ahead": days_ahead,
        "date_range": {
            "from": now.strftime("%Y-%m-%d"),
            "to": future.strftime("%Y-%m-%d"),
        },
        "data_source": data_source,
        "data_available": len(top_ipos) > 0,
        "message": None if top_ipos else "No upcoming IPO data available. Configure a Finnhub API key for real-time IPO calendar data.",
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/macro/summary")
async def get_macro_summary():
    """Get macroeconomic indicators summary."""
    from broker_agents.api.routes.agents import _agents

    macro_monitor = _agents.get("macro_monitor")
    if macro_monitor:
        summary = macro_monitor.get_macro_summary()
    else:
        summary = {
            "indicators": {},
            "market_outlook": "unknown",
            "last_updated": None,
        }

    return summary


@router.get("/top-movers", response_model=TopMoversResponseSchema)
async def get_top_movers(limit: int = Query(default=10, le=20)):
    """Get top gainers, losers, and most active stocks."""
    yf = get_yfinance_source()

    movers = await yf.get_top_movers(limit=limit)

    return TopMoversResponseSchema(
        gainers=[
            {
                "symbol": m["symbol"],
                "name": m.get("name", m["symbol"]),
                "price": m.get("price", 0),
                "change": m.get("change", 0),
                "change_percent": m.get("change_percent", 0),
                "volume": m.get("volume", 0),
                "market_cap": m.get("market_cap"),
                "sector": m.get("sector"),
            }
            for m in movers.get("gainers", [])
        ],
        losers=[
            {
                "symbol": m["symbol"],
                "name": m.get("name", m["symbol"]),
                "price": m.get("price", 0),
                "change": m.get("change", 0),
                "change_percent": m.get("change_percent", 0),
                "volume": m.get("volume", 0),
                "market_cap": m.get("market_cap"),
                "sector": m.get("sector"),
            }
            for m in movers.get("losers", [])
        ],
        most_active=[
            {
                "symbol": m["symbol"],
                "name": m.get("name", m["symbol"]),
                "price": m.get("price", 0),
                "change": m.get("change", 0),
                "change_percent": m.get("change_percent", 0),
                "volume": m.get("volume", 0),
                "market_cap": m.get("market_cap"),
                "sector": m.get("sector"),
            }
            for m in movers.get("most_active", [])
        ],
        timestamp=datetime.now(),
    )


@router.get("/{symbol}/fundamentals")
async def get_stock_fundamentals(symbol: str):
    """Get fundamental stats for a stock (P/E, EPS, revenue, etc.)."""
    yf = get_yfinance_source()

    try:
        fundamentals = await yf.get_fundamentals(symbol.upper())
        return fundamentals
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{symbol}", response_model=StockDetailSchema)
async def get_stock(symbol: str):
    """Get detailed stock information."""
    yf = get_yfinance_source()

    try:
        info = await yf.get_company_info(symbol.upper())
        quote = await yf.get_quote(symbol.upper())

        return StockDetailSchema(
            id=hash(symbol) % 10000,
            symbol=symbol.upper(),
            name=info.name,
            sector=info.sector,
            industry=info.industry,
            market_cap=info.market_cap,
            exchange=info.exchange,
            created_at=datetime.now(),
            latest_price=quote.price if quote else None,
            price_change=quote.change if quote else None,
            price_change_percent=quote.change_percent if quote else None,
            volume=quote.volume if quote else None,
        )
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Stock not found: {symbol}")


@router.get("/{symbol}/history", response_model=list[OHLCVSchema])
async def get_stock_history(
    symbol: str,
    period: str = Query(default="1y", regex="^(1d|5d|1mo|3mo|6mo|1y|2y|5y|max)$"),
    interval: str = Query(default="1d", regex="^(1m|5m|15m|30m|1h|1d|1wk|1mo)$"),
):
    """Get historical price data for a stock."""
    yf = get_yfinance_source()

    try:
        df = await yf.get_historical_data(
            symbol.upper(), period=period, interval=interval
        )

        if df.empty:
            raise HTTPException(status_code=404, detail="No historical data found")

        history = []
        for _, row in df.iterrows():
            history.append(
                OHLCVSchema(
                    timestamp=row["timestamp"],
                    open=row["open"],
                    high=row["high"],
                    low=row["low"],
                    close=row["close"],
                    volume=int(row["volume"]),
                    adjusted_close=row.get("adjusted_close"),
                )
            )

        return history

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{symbol}/indicators", response_model=TechnicalIndicatorsSchema)
async def get_technical_indicators(symbol: str):
    """Get current technical indicators for a stock."""
    yf = get_yfinance_source()

    try:
        df = await yf.get_historical_data(symbol.upper(), period="6mo", interval="1d")

        if df.empty:
            raise HTTPException(status_code=404, detail="No data found for indicators")

        # Calculate indicators
        df = calculate_indicators(df)
        indicators = get_latest_indicators(df)

        return TechnicalIndicatorsSchema(
            symbol=symbol.upper(),
            timestamp=datetime.now(),
            rsi=indicators.get("rsi"),
            macd=indicators.get("macd"),
            macd_signal=indicators.get("macd_signal"),
            macd_histogram=indicators.get("macd_histogram"),
            sma_20=indicators.get("sma_20"),
            sma_50=indicators.get("sma_50"),
            sma_200=indicators.get("sma_200"),
            ema_12=indicators.get("ema_12"),
            ema_26=indicators.get("ema_26"),
            bollinger_upper=indicators.get("bollinger_upper"),
            bollinger_middle=indicators.get("bollinger_middle"),
            bollinger_lower=indicators.get("bollinger_lower"),
            atr=indicators.get("atr"),
            adx=indicators.get("adx"),
            volume_sma=indicators.get("volume_sma"),
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
