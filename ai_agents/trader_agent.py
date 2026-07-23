"""
Trader Agent
============
The main decision-making agent that manages a simulated stock portfolio.

Architecture Overview:
----------------------
Each Trader has a persona (name + strategy) and manages a portfolio
stored in SQLite. On each run, the Trader:

  1. Reads current account state from MCP resource
  2. Calls the Researcher sub-agent (as a tool) to gather market intelligence
  3. Uses market data tools to check prices
  4. Makes buy/sell decisions via account tools
  5. Sends a push notification summarizing the activity
  6. Alternates between "trade" mode and "rebalance" mode each run

Model Support:
--------------
Traders can run on different LLM backends via the get_model() helper:
  - OpenAI models (default): "google/gemma-3-27b-it:free", "gpt-4.1-mini"
  - DeepSeek:  "deepseek-chat"
  - Google:    "gemini-2.5-flash-preview-04-17"
  - xAI Grok:  "grok-3-mini-beta"
  - OpenRouter: "anthropic/claude-3-5-sonnet" (format: "provider/model")

Multi-model support demonstrates the SDK's model-agnostic design.

AsyncExitStack Pattern:
-----------------------
MCP servers are spawned as subprocesses and must be properly started
and stopped. We use AsyncExitStack to manage multiple async context
managers cleanly without deeply nested `async with` blocks.
"""

import sys
import os
import json
from contextlib import AsyncExitStack

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents import Agent, Runner, trace
from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI
from agents import OpenAIChatCompletionsModel
from dotenv import load_dotenv

from ai_agents.prompts import (
    trader_system_prompt,
    trade_execution_message,
    rebalance_message,
)
from ai_agents.researcher_agent import create_researcher_tool
from ai_agents.tracer import make_trace_id
from mcp_client.client import read_account_resource, read_strategy_resource
from config.mcp_config import trader_mcp_server_params, researcher_mcp_server_params

load_dotenv(override=True)

# ------------------------------------------------------------------
# API Client Setup (for multi-model support)
# ------------------------------------------------------------------

MAX_TURNS = 30      # Max LLM turns per trading session (prevents infinite loops)

# Alternative LLM providers (optional — only needed if USE_MANY_MODELS=true)
_deepseek_client = AsyncOpenAI(
    base_url="https://api.deepseek.com/v1",
    api_key=os.getenv("DEEPSEEK_API_KEY", "not-set"),
)
_grok_client = AsyncOpenAI(
    base_url="https://api.x.ai/v1",
    api_key=os.getenv("GROK_API_KEY", "not-set"),
)
_gemini_client = AsyncOpenAI(
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=os.getenv("GOOGLE_API_KEY", "not-set"),
)
_openrouter_client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY", "not-set"),
)


def get_model(model_name: str):
    """
    Return an appropriate model object for the given model name.

    The OpenAI Agents SDK uses model name strings for OpenAI models,
    but requires an OpenAIChatCompletionsModel wrapper for other providers
    that implement the OpenAI-compatible API.

    Args:
        model_name: Model identifier (e.g., "google/gemma-3-27b-it:free", "deepseek-chat",
                    "gemini-2.5-flash-preview-04-17", "anthropic/claude-3-5-sonnet")

    Returns:
        String (for OpenAI) or OpenAIChatCompletionsModel (for other providers)
    """
    if "/" in model_name:
        # OpenRouter format: "provider/model-name"
        return OpenAIChatCompletionsModel(
            model=model_name, openai_client=_openrouter_client
        )
    elif "deepseek" in model_name:
        return OpenAIChatCompletionsModel(
            model=model_name, openai_client=_deepseek_client
        )
    elif "grok" in model_name:
        return OpenAIChatCompletionsModel(
            model=model_name, openai_client=_grok_client
        )
    elif "gemini" in model_name:
        return OpenAIChatCompletionsModel(
            model=model_name, openai_client=_gemini_client
        )
    else:
        # Default: pass the model name string directly (OpenAI models)
        return model_name


# ------------------------------------------------------------------
# Trader Class
# ------------------------------------------------------------------

class Trader:
    """
    Manages a single AI trading agent through its full lifecycle.

    Each Trader instance represents one trader persona (e.g., "Warren")
    with a unique investment strategy, portfolio, and trading model.

    Attributes:
        name:       Trader's name (must match account in database)
        lastname:   Display surname (e.g., "Patience" for Warren)
        model_name: LLM model identifier
        do_trade:   Alternates True/False each run (trade vs. rebalance)
    """

    def __init__(
        self,
        name: str,
        lastname: str = "Trader",
        model_name: str = "google/gemma-3-27b-it:free",
    ) -> None:
        self.name = name
        self.lastname = lastname
        self.model_name = model_name
        self.do_trade = True    # First run = trade, second = rebalance, alternating

    async def _get_account_report(self) -> str:
        """
        Fetch current account state via MCP client and strip the
        portfolio_value_time_series (too large to pass to LLM context).

        Returns:
            JSON string of account state without time series data
        """
        account_json_str = await read_account_resource(self.name)
        account_data = json.loads(account_json_str)
        account_data.pop("portfolio_value_time_series", None)   # Save tokens
        return json.dumps(account_data)

    async def _create_agent(
        self,
        trader_mcp_servers: list[MCPServerStdio],
        researcher_mcp_servers: list[MCPServerStdio],
    ) -> Agent:
        """
        Create the Trader agent with all tools connected.

        The agent gets:
          - Researcher as a tool (via agent-as-tool pattern)
          - Direct access to Trader MCP servers (accounts, market, notifications)

        Args:
            trader_mcp_servers:     Connected servers for trading operations
            researcher_mcp_servers: Connected servers for research operations

        Returns:
            Configured Agent ready to run
        """
        researcher_tool = await create_researcher_tool(
            researcher_mcp_servers, self.model_name
        )
        agent = Agent(
            name=self.name,
            instructions=trader_system_prompt(self.name),
            model=get_model(self.model_name),
            tools=[researcher_tool],        # Researcher is a tool, not a direct MCP server
            mcp_servers=trader_mcp_servers, # Direct access to account/market/notification tools
        )
        return agent

    async def _run_trading_session(
        self,
        trader_mcp_servers: list[MCPServerStdio],
        researcher_mcp_servers: list[MCPServerStdio],
    ) -> None:
        """
        Execute one complete trading session (research → decide → trade).

        Args:
            trader_mcp_servers:     Active MCP servers for trading
            researcher_mcp_servers: Active MCP servers for research
        """
        agent = await self._create_agent(trader_mcp_servers, researcher_mcp_servers)

        # Gather current state to inject into the user message
        account_report = await self._get_account_report()
        strategy = await read_strategy_resource(self.name)

        # Build the user message based on mode (trade vs. rebalance)
        if self.do_trade:
            message = trade_execution_message(self.name, strategy, account_report)
        else:
            message = rebalance_message(self.name, strategy, account_report)

        # Run the agent — it will make multiple tool calls until done
        await Runner.run(agent, message, max_turns=MAX_TURNS)

    async def _run_with_mcp_servers(self) -> None:
        """
        Spawn all required MCP server processes and run the trading session.

        Uses AsyncExitStack to cleanly manage multiple async context managers.
        All MCP servers are started before the session and stopped after.
        """
        # Start trader MCP servers (accounts, notifications, market)
        async with AsyncExitStack() as trader_stack:
            trader_mcp_servers = [
                await trader_stack.enter_async_context(
                    MCPServerStdio(params, client_session_timeout_seconds=120)
                )
                for params in trader_mcp_server_params
            ]

            # Start researcher MCP servers (fetch, brave-search, memory)
            async with AsyncExitStack() as researcher_stack:
                researcher_mcp_servers = [
                    await researcher_stack.enter_async_context(
                        MCPServerStdio(params, client_session_timeout_seconds=120)
                    )
                    for params in researcher_mcp_server_params(self.name)
                ]

                await self._run_trading_session(
                    trader_mcp_servers, researcher_mcp_servers
                )

    async def run(self) -> None:
        """
        Run one complete trading cycle with tracing.

        Alternates between trade mode and rebalance mode on each call.
        All activity is wrapped in an OpenAI trace for debugging.

        This is the main entry point called by main.py.
        """
        session_type = "trading" if self.do_trade else "rebalancing"
        trace_name = f"{self.name}-{session_type}"
        trace_id = make_trace_id(self.name.lower())

        try:
            with trace(trace_name, trace_id=trace_id):
                await self._run_with_mcp_servers()
        except Exception as e:
            print(f"[ERROR] Trader {self.name} encountered an error: {e}")
            raise

        # Flip mode for next run
        self.do_trade = not self.do_trade
