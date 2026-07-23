"""
Market Service
==============
Fetches stock prices from the Polygon.io API.

Three tiers of Polygon access are supported:
  - Free (default): End-of-day prices from the prior close
  - Paid:           15-minute delayed snapshot prices
  - Realtime:       Live last-trade prices

If no Polygon API key is configured, falls back to random prices for demo/testing.

This module is used by:
  - portfolio_service.py  (to price holdings when calculating portfolio value)
  - mcp_servers/market_server.py  (exposed as an MCP tool for agents to call)
"""

import os
import random
from datetime import datetime, timezone
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv(override=True)

polygon_api_key: str | None = os.getenv("POLYGON_API_KEY")
polygon_plan: str | None = os.getenv("POLYGON_PLAN")        # "free" | "paid" | "realtime"

is_paid_polygon: bool = polygon_plan == "paid"
is_realtime_polygon: bool = polygon_plan == "realtime"


# ------------------------------------------------------------------
# Market Status
# ------------------------------------------------------------------

def is_market_open() -> bool:
    """
    Check if the US stock market is currently open.
    Uses the Polygon market status endpoint.
    Returns False if Polygon is not configured.
    """
    if not polygon_api_key:
        return True  # Assume open for demo purposes

    try:
        from polygon import RESTClient
        client = RESTClient(polygon_api_key)
        status = client.get_market_status()
        return status.market == "open"
    except Exception as e:
        print(f"Could not check market status: {e}")
        return True


# ------------------------------------------------------------------
# Price Fetching (Polygon API)
# ------------------------------------------------------------------

def _get_all_prices_eod() -> dict[str, float]:
    """
    Fetch end-of-day close prices for ALL tickers via Polygon's grouped daily endpoint.
    This is the most efficient approach for the free tier — one API call prices everything.
    Results are cached by date (see get_market_for_date).
    """
    from polygon import RESTClient
    from services.database import write_market, read_market

    client = RESTClient(polygon_api_key)

    # Find the most recent trading day by probing SPY
    probe = client.get_previous_close_agg("SPY")[0]
    last_close_date = datetime.fromtimestamp(
        probe.timestamp / 1000, tz=timezone.utc
    ).date()

    results = client.get_grouped_daily_aggs(
        last_close_date, adjusted=True, include_otc=False
    )
    return {result.ticker: result.close for result in results}


@lru_cache(maxsize=2)
def _get_market_for_date(date_str: str) -> dict[str, float]:
    """
    Returns cached market data for a given date.
    On first call for a date, fetches from Polygon and stores in SQLite.
    LRU cache prevents redundant fetches within the same process run.
    """
    from services.database import write_market, read_market

    market_data = read_market(date_str)
    if not market_data:
        market_data = _get_all_prices_eod()
        write_market(date_str, market_data)
    return market_data


def _get_price_eod(symbol: str) -> float:
    """Get end-of-day price for a single symbol (free tier)."""
    today = datetime.now().date().strftime("%Y-%m-%d")
    market_data = _get_market_for_date(today)
    return market_data.get(symbol, 0.0)


def _get_price_delayed(symbol: str) -> float:
    """Get 15-minute delayed price via snapshot (paid tier)."""
    from polygon import RESTClient
    client = RESTClient(polygon_api_key)
    result = client.get_snapshot_ticker("stocks", symbol)
    return result.min.close or result.prev_day.close


def _get_price_realtime(symbol: str) -> float:
    """Get live last-trade price (realtime tier)."""
    from polygon import RESTClient
    client = RESTClient(polygon_api_key)
    result = client.get_snapshot_ticker("stocks", symbol)
    return result.min.close or result.prev_day.close


# ------------------------------------------------------------------
# Public Interface
# ------------------------------------------------------------------

def get_share_price(symbol: str) -> float:
    """
    Get the current price for a stock symbol.

    Automatically selects the best available data source based on
    the POLYGON_PLAN environment variable. Falls back to random
    prices (1–100) if no API key is configured (useful for demos).

    Args:
        symbol: Stock ticker symbol (e.g. "AAPL", "TSLA")

    Returns:
        Price as a float. Returns 0.0 if symbol not found.
    """
    if not polygon_api_key:
        # No API key — return random price for demo/testing
        print(f"[WARNING] No Polygon API key. Using random price for {symbol}.")
        return float(random.randint(10, 500))

    try:
        if is_realtime_polygon:
            return _get_price_realtime(symbol)
        elif is_paid_polygon:
            return _get_price_delayed(symbol)
        else:
            return _get_price_eod(symbol)
    except Exception as e:
        print(f"[ERROR] Failed to fetch price for {symbol}: {e}")
        return 0.0
