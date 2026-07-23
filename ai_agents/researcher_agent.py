"""
Researcher Agent
================
A specialized sub-agent that handles all web research tasks.

Design Pattern: Agent-as-Tool
------------------------------
The Researcher is not called directly by the user. Instead, it is
converted into a "tool" that the Trader agent can call. This is the
"agent-as-tool" pattern from the OpenAI Agents SDK.

How it works:
  1. Trader decides it needs market research
  2. Trader calls the "Researcher" tool with a research query
  3. The Researcher agent spins up, uses its MCP tools to search the web
  4. Researcher returns a comprehensive summary
  5. Trader uses this summary to make trading decisions

Why a separate Researcher agent?
  - Separation of concerns: trading logic vs. information gathering
  - The Researcher can use different models or tools than the Trader
  - Easier to debug: you can test research independently
  - The Researcher's memory (knowledge graph) builds up over time

MCP Servers used by Researcher:
  - mcp-server-fetch:          Download and read full webpage content
  - server-brave-search:       Search the web via Brave Search API
  - mcp-memory-libsql:         Persistent knowledge graph per trader
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents import Agent, Tool
from agents.mcp import MCPServerStdio

from ai_agents.prompts import researcher_system_prompt, researcher_tool_description


async def create_researcher_agent(
    mcp_servers: list[MCPServerStdio],
    model_name: str = "google/gemma-3-27b-it:free",
) -> Agent:
    """
    Create a Researcher agent with the given MCP servers.

    The Researcher agent has access to web search and memory tools
    to gather and retain financial information.

    Args:
        mcp_servers: List of connected MCPServerStdio instances
                     (fetch, brave-search, memory)
        model_name:  LLM model to use for the researcher

    Returns:
        Configured Agent ready to be used or converted to a tool
    """
    researcher = Agent(
        name="Researcher",
        instructions=researcher_system_prompt(),
        model=model_name,
        mcp_servers=mcp_servers,
    )
    return researcher


async def create_researcher_tool(
    mcp_servers: list[MCPServerStdio],
    model_name: str = "google/gemma-3-27b-it:free",
) -> Tool:
    """
    Create the Researcher as a callable tool for the Trader agent.

    The .as_tool() method from OpenAI Agents SDK converts an Agent
    into a Tool that another agent can call. The tool_description
    tells the Trader agent what this tool does and when to use it.

    Args:
        mcp_servers: Connected MCP servers for the researcher
        model_name:  LLM model for the researcher

    Returns:
        Tool that the Trader agent can invoke for research tasks
    """
    researcher = await create_researcher_agent(mcp_servers, model_name)
    return researcher.as_tool(
        tool_name="Researcher",
        tool_description=researcher_tool_description(),
    )
