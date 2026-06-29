"""
Market MCP Server
=================
Exposes stock price lookup as an MCP tool for agents.

This is used when NOT using the Polygon MCP server directly.
For free-tier Polygon users, this server wraps our market_service
and exposes it via the MCP protocol.

Run this server with:
    uv run mcp_servers/market_server.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mcp.server.fastmcp import FastMCP
from services.market_service import get_share_price

mcp = FastMCP("market_server")


@mcp.tool()
async def lookup_share_price(symbol: str) -> float:
    """
    Look up the current price of a stock.

    Returns the most recent available price based on your Polygon plan:
    - Free plan:     End-of-day price from prior close
    - Paid plan:     15-minute delayed price
    - Realtime plan: Live last-trade price

    Args:
        symbol: Stock ticker symbol (e.g., "AAPL", "TSLA", "SPY")

    Returns:
        Price per share as a float. Returns 0.0 if symbol not found.
    """
    return get_share_price(symbol)


if __name__ == "__main__":
    mcp.run(transport="stdio")
