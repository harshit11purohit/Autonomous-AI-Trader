"""
Main Application Runner
========================
Orchestrates all trader agents, running them on a configurable schedule.

What this does:
  1. Creates 4 trader agents (Warren, George, Ray, Cathie)
  2. Checks if the market is open (optional — see .env)
  3. Runs all traders concurrently using asyncio.gather()
  4. Waits N minutes and repeats

How to run:
    python main.py

Environment Variables:
    RUN_EVERY_N_MINUTES          : How often to run (default: 60)
    RUN_EVEN_WHEN_MARKET_CLOSED  : Run outside market hours (default: false)
    USE_MANY_MODELS              : Use different models per trader (default: false)
"""

import asyncio
import os
from typing import List
from dotenv import load_dotenv

from ai_agents.trader_agent import Trader
from ai_agents.tracer import LogTracer
from agents import add_trace_processor
from services.market_service import is_market_open

load_dotenv(override=True)

# ------------------------------------------------------------------
# Configuration from environment
# ------------------------------------------------------------------

RUN_EVERY_N_MINUTES: int = int(os.getenv("RUN_EVERY_N_MINUTES", "60"))
RUN_EVEN_WHEN_MARKET_CLOSED: bool = (
    os.getenv("RUN_EVEN_WHEN_MARKET_CLOSED", "false").strip().lower() == "true"
)
USE_MANY_MODELS: bool = (
    os.getenv("USE_MANY_MODELS", "false").strip().lower() == "true"
)

# ------------------------------------------------------------------
# Trader Roster
# ------------------------------------------------------------------

# Each trader has: name (matches DB account), last name (display), strategy persona
TRADER_ROSTER = [
    {"name": "Warren", "lastname": "Patience"},   # Value investor (Buffett-inspired)
    {"name": "George",  "lastname": "Bold"},       # Macro trader (Soros-inspired)
    {"name": "Ray",     "lastname": "Systematic"}, # Risk parity (Dalio-inspired)
    {"name": "Cathie",  "lastname": "Crypto"},     # Innovation investor (Wood-inspired)
]

# Model assignment — default: all use GPT-4o-mini (cost-effective)
# Set USE_MANY_MODELS=true in .env to use different models per trader
if USE_MANY_MODELS:
    MODEL_NAMES = [
        "gpt-4.1-mini",
        "deepseek-chat",
        "gemini-2.5-flash-preview-04-17",
        "grok-3-mini-beta",
    ]
else:
    MODEL_NAMES = ["gpt-4o-mini"] * len(TRADER_ROSTER)


def create_traders() -> List[Trader]:
    """
    Instantiate all trader agents.

    Returns:
        List of Trader instances, one per entry in TRADER_ROSTER
    """
    traders = []
    for roster_entry, model_name in zip(TRADER_ROSTER, MODEL_NAMES):
        trader = Trader(
            name=roster_entry["name"],
            lastname=roster_entry["lastname"],
            model_name=model_name,
        )
        traders.append(trader)
        print(f"Created trader: {trader.name} ({model_name})")
    return traders


async def run_trading_cycle(traders: List[Trader]) -> None:
    """
    Run one trading cycle for all traders concurrently.

    asyncio.gather() runs all trader.run() coroutines in parallel,
    so all 4 traders research and trade at the same time.

    Args:
        traders: List of initialized Trader instances
    """
    print(f"\n{'='*50}")
    print(f"Starting trading cycle for {len(traders)} traders")
    print(f"{'='*50}\n")

    # Run all traders concurrently (parallel, not sequential)
    await asyncio.gather(*[trader.run() for trader in traders])

    print(f"\n{'='*50}")
    print("Trading cycle complete.")
    print(f"{'='*50}\n")


async def run_scheduler() -> None:
    """
    Main scheduler loop: runs trading cycles on a fixed interval.

    The loop:
      1. Check if market is open (unless RUN_EVEN_WHEN_MARKET_CLOSED=true)
      2. If open, run all traders concurrently
      3. Wait RUN_EVERY_N_MINUTES minutes
      4. Repeat forever
    """
    # Register our custom tracer to log agent activity to SQLite
    add_trace_processor(LogTracer())

    traders = create_traders()

    print(f"\nScheduler started — running every {RUN_EVERY_N_MINUTES} minute(s)")
    print(f"Run even when market is closed: {RUN_EVEN_WHEN_MARKET_CLOSED}")
    print(f"Use many models: {USE_MANY_MODELS}\n")

    while True:
        if RUN_EVEN_WHEN_MARKET_CLOSED or is_market_open():
            await run_trading_cycle(traders)
        else:
            print("Market is currently closed. Skipping this cycle.")
            print(f"Next check in {RUN_EVERY_N_MINUTES} minute(s)...\n")

        # Wait before the next cycle
        await asyncio.sleep(RUN_EVERY_N_MINUTES * 60)


if __name__ == "__main__":
    print("Autonomous Trader — AI-Powered Trading Simulation")
    print("=" * 50)
    asyncio.run(run_scheduler())
