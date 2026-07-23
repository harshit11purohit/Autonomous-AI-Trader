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

"""
MCP Configuration
=================
Central configuration for all MCP server connection parameters.
"""

import os
from dotenv import load_dotenv
from services.market_service import is_paid_polygon, is_realtime_polygon

load_dotenv(override=True)

_polygon_api_key: str | None = os.getenv("POLYGON_API_KEY")


# ------------------------------------------------------------------
# Market MCP Server
# ------------------------------------------------------------------

if is_paid_polygon or is_realtime_polygon:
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
    _market_mcp: dict = {
        "command": "uv",
        "args": ["run", "mcp_servers/market_server.py"],
    }


# ------------------------------------------------------------------
# Trader MCP Servers
# ------------------------------------------------------------------

trader_mcp_server_params: list[dict] = [
    {
        "command": "uv",
        "args": ["run", "mcp_servers/accounts_server.py"],
    },
    {
        "command": "uv",
        "args": ["run", "mcp_servers/notification_server.py"],
    },
    _market_mcp,
]


# ------------------------------------------------------------------
# Researcher MCP Servers
# ------------------------------------------------------------------


def researcher_mcp_server_params(trader_name: str) -> list[dict]:
    memory_db_path = f"file:./memory/{trader_name.lower()}.db"

    return [
        # Fetch tool
        {
            "command": "uvx",
            "args": ["mcp-server-fetch"],
        },
        # DuckDuckGo Search MCP
        {
            "command": "uv",
            "args": ["run", "mcp_servers/duckduckgo_server.py"],
        },
        # Memory MCP
        {
            "command": "npx",
            "args": ["-y", "mcp-memory-libsql"],
            "env": {"LIBSQL_URL": memory_db_path},
        },
    ]
