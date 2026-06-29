"""
Accounts MCP Server
===================
Exposes account management operations as MCP tools and resources.

What is an MCP Server?
-----------------------
An MCP (Model Context Protocol) server is a separate process that exposes
"tools" to AI agents via a standard protocol. The agent doesn't call Python
functions directly — instead, it sends a JSON message to this server asking it
to call a tool, and the server returns the result.

This design means:
  - Tools are sandboxed in a separate process
  - Any agent (regardless of framework) can use these tools
  - Tools can be swapped without changing agent code

Tools exposed:
  - get_balance      : Check current cash balance
  - get_holdings     : List all stock positions
  - buy_shares       : Execute a buy order
  - sell_shares      : Execute a sell order
  - change_strategy  : Update the trader's investment strategy

Resources exposed:
  - accounts://accounts_server/{name}   : Full account report (JSON)
  - accounts://strategy/{name}          : Current investment strategy text

Run this server with:
    uv run mcp_servers/accounts_server.py
"""

import sys
import os

# Add project root to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mcp.server.fastmcp import FastMCP
from services.portfolio_service import Account

# FastMCP handles the MCP protocol automatically
# It creates a server with a given name and manages tool registration
mcp = FastMCP("accounts_server")


# ------------------------------------------------------------------
# MCP Tools (callable by agents)
# ------------------------------------------------------------------

@mcp.tool()
async def get_balance(name: str) -> float:
    """
    Get the current cash balance for a trader account.

    Args:
        name: The trader's name (e.g., "Warren", "George")
    """
    return Account.get(name).balance


@mcp.tool()
async def get_holdings(name: str) -> dict[str, int]:
    """
    Get all current stock holdings for a trader.

    Args:
        name: The trader's name

    Returns:
        Dict mapping stock symbol to quantity held (e.g., {"AAPL": 10, "TSLA": 5})
    """
    return Account.get(name).holdings


@mcp.tool()
async def buy_shares(name: str, symbol: str, quantity: int, rationale: str) -> str:
    """
    Execute a buy order for a given stock.

    The agent must provide a rationale explaining why it is buying.
    This is stored in the transaction history for auditing.

    Args:
        name:      The trader's account name
        symbol:    Stock ticker symbol (e.g., "AAPL")
        quantity:  Number of shares to buy
        rationale: The agent's reasoning for this trade
    """
    return Account.get(name).buy_shares(symbol, quantity, rationale)


@mcp.tool()
async def sell_shares(name: str, symbol: str, quantity: int, rationale: str) -> str:
    """
    Execute a sell order for a given stock.

    Args:
        name:      The trader's account name
        symbol:    Stock ticker symbol (e.g., "AAPL")
        quantity:  Number of shares to sell
        rationale: The agent's reasoning for this trade
    """
    return Account.get(name).sell_shares(symbol, quantity, rationale)


@mcp.tool()
async def change_strategy(name: str, strategy: str) -> str:
    """
    Update a trader's investment strategy.

    The agent can call this if it decides to evolve its approach
    based on market conditions or performance.

    Args:
        name:     The trader's account name
        strategy: New strategy description
    """
    return Account.get(name).change_strategy(strategy)


# ------------------------------------------------------------------
# MCP Resources (readable by agents via URI)
# ------------------------------------------------------------------

@mcp.resource("accounts://accounts_server/{name}")
async def read_account_resource(name: str) -> str:
    """
    Full account report for a trader.

    The agent reads this at the start of each run to understand
    its current financial position before making trading decisions.

    URI pattern: accounts://accounts_server/{trader_name}
    """
    account = Account.get(name.lower())
    return account.report()


@mcp.resource("accounts://strategy/{name}")
async def read_strategy_resource(name: str) -> str:
    """
    The trader's current investment strategy.

    This is injected into the agent's instructions so it knows
    its persona and trading philosophy.

    URI pattern: accounts://strategy/{trader_name}
    """
    account = Account.get(name.lower())
    return account.get_strategy()


if __name__ == "__main__":
    mcp.run(transport="stdio")
