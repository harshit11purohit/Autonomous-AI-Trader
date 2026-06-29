"""
MCP Configuration
=================
Central configuration for all MCP server connection parameters.

Each MCP server is defined as a dict with:
  - command: The executable to run (e.g., "uv", "uvx", "npx")
  - args:    Command-line arguments
  - env:     Optional environment variables for the server process

This is the single place to add, remove, or modify MCP servers.
The Trader and Researcher agents import their server lists from here.

Trader MCP Servers:
  1. accounts_server  - Buy/sell shares, check balance, view holdings
  2. notification_server - Send push notifications after trading
  3. market_server    - Look up stock prices

Researcher MCP Servers:
  1. mcp-server-fetch       - Fetch full webpage content (headless browser)
  2. server-brave-search    - Search the web via Brave Search API
  3. mcp-memory-libsql      - Persistent knowledge graph (per trader)

The memory server uses a separate SQLite file per trader (stored in ./memory/)
so each trader builds its own knowledge base independently.
"""

import os
from dotenv import load_dotenv
from services.market_service import is_paid_polygon, is_realtime_polygon

load_dotenv(override=True)

_brave_api_key: str | None = os.getenv("BRAVE_API_KEY")
_polygon_api_key: str | None = os.getenv("POLYGON_API_KEY")

_brave_env = {"BRAVE_API_KEY": _brave_api_key} if _brave_api_key else {}


# ------------------------------------------------------------------
# Market MCP Server
# Select the best market data source based on Polygon plan tier
# ------------------------------------------------------------------

if is_paid_polygon or is_realtime_polygon:
    # Use the official Polygon MCP server (richer tools: indicators, fundamentals)
    _market_mcp: dict = {
        "command": "uvx",
        "args": [
            "--from",
            "git+https://github.com/polygon-io/mcp_polygon@v0.1.0",
            "mcp_polygon",
        ],
        "env": {"POLYGON_API_KEY": _polygon_api_key},
    }
else:
    # Use our own lightweight market server (wraps Polygon free-tier EOD prices)
    _market_mcp: dict = {
        "command": "uv",
        "args": ["run", "mcp_servers/market_server.py"],
    }


# ------------------------------------------------------------------
# Trader MCP Server List
# These servers are connected to every Trader agent
# ------------------------------------------------------------------

trader_mcp_server_params: list[dict] = [
    # Account management — buy, sell, check balance, view holdings
    {"command": "uv", "args": ["run", "mcp_servers/accounts_server.py"]},

    # Push notifications — send trade summaries to phone
    {"command": "uv", "args": ["run", "mcp_servers/notification_server.py"]},

    # Market data — look up stock prices
    _market_mcp,
]


# ------------------------------------------------------------------
# Researcher MCP Server List (per-trader, for memory isolation)
# ------------------------------------------------------------------

def researcher_mcp_server_params(trader_name: str) -> list[dict]:
    """
    Build MCP server list for the Researcher agent.

    The memory server is trader-specific so each trader maintains
    its own knowledge graph independently.

    Args:
        trader_name: Used to create a unique memory database per trader

    Returns:
        List of MCP server parameter dicts
    """
    memory_db_path = f"file:./memory/{trader_name.lower()}.db"

    return [
        # Fetch tool: downloads full webpage content for deep research
        {"command": "uvx", "args": ["mcp-server-fetch"]},

        # Brave Search: searches the web for financial news and data
        {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-brave-search"],
            "env": _brave_env,
        },

        # Memory: persistent knowledge graph stored in LibSQL (SQLite-compatible)
        # Lets the researcher remember companies, stocks, and insights across sessions
        {
            "command": "npx",
            "args": ["-y", "mcp-memory-libsql"],
            "env": {"LIBSQL_URL": memory_db_path},
        },
    ]
