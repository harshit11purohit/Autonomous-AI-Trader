"""
MCP Client
==========
Provides helper functions for connecting to MCP servers and reading resources.

What is an MCP Client?
-----------------------
While MCP Servers expose tools, an MCP Client is the code that connects to
those servers and calls their tools/resources. In this project, the
OpenAI Agents SDK handles most of the tool-calling automatically, but we
need the MCP client directly in two cases:

1. Reading MCP "resources" (like account data) before creating an agent
2. Inspecting available tools for debugging

The `mcp` library provides `stdio_client` which spawns the server process
and communicates with it over stdin/stdout — the MCP "stdio transport."

Usage:
    # Read a trader's account data
    account_json = await read_account_resource("Warren")

    # Read a trader's strategy
    strategy = await read_strategy_resource("Warren")
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import mcp
from mcp.client.stdio import stdio_client
from mcp import StdioServerParameters

# Path to accounts server (relative to project root)
_ACCOUNTS_SERVER_PARAMS = StdioServerParameters(
    command="uv",
    args=["run", "mcp_servers/accounts_server.py"],
    env=None,
)


async def read_account_resource(name: str) -> str:
    """
    Read a trader's full account report via the accounts MCP server.

    This is called before creating the Trader agent so we can inject
    the current account state into the agent's instructions.

    Args:
        name: Trader name (e.g., "Warren")

    Returns:
        JSON string with full account details (balance, holdings, P&L, etc.)
    """
    async with stdio_client(_ACCOUNTS_SERVER_PARAMS) as streams:
        async with mcp.ClientSession(*streams) as session:
            await session.initialize()
            result = await session.read_resource(
                f"accounts://accounts_server/{name}"
            )
            return result.contents[0].text


async def read_strategy_resource(name: str) -> str:
    """
    Read a trader's investment strategy via the accounts MCP server.

    Args:
        name: Trader name (e.g., "Warren")

    Returns:
        Plain text description of the trader's investment strategy
    """
    async with stdio_client(_ACCOUNTS_SERVER_PARAMS) as streams:
        async with mcp.ClientSession(*streams) as session:
            await session.initialize()
            result = await session.read_resource(
                f"accounts://strategy/{name}"
            )
            return result.contents[0].text


async def list_available_tools(server_params: StdioServerParameters) -> list:
    """
    List all tools available on a given MCP server.
    Useful for debugging and understanding what tools the agent has access to.

    Args:
        server_params: Connection parameters for the MCP server

    Returns:
        List of MCP Tool objects with name, description, and input schema
    """
    async with stdio_client(server_params) as streams:
        async with mcp.ClientSession(*streams) as session:
            await session.initialize()
            tools_result = await session.list_tools()
            return tools_result.tools
