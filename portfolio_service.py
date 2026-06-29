"""
Portfolio Service
=================
Core business logic for managing trader accounts, holdings, and transactions.

Each trader has an Account stored in SQLite. The account tracks:
  - Cash balance
  - Stock holdings (symbol -> quantity)
  - Transaction history (with agent rationale for each trade)
  - Portfolio value over time (for charting in the dashboard)
"""

from pydantic import BaseModel
import json
from datetime import datetime

from services.market_service import get_share_price
from services.database import write_account, read_account, write_log
from dotenv import load_dotenv

load_dotenv(override=True)

INITIAL_BALANCE: float = 10_000.0   # Each trader starts with $10,000
SPREAD: float = 0.002               # 0.2% bid-ask spread applied on every trade


class Transaction(BaseModel):
    """Represents a single buy or sell transaction."""
    symbol:    str
    quantity:  int      # Positive = buy, Negative = sell
    price:     float    # Price per share (after spread)
    timestamp: str
    rationale: str      # Agent's stated reason — stored for auditing

    def total(self) -> float:
        """Total dollar value of this transaction."""
        return abs(self.quantity) * self.price

    def __repr__(self) -> str:
        direction = "Bought" if self.quantity > 0 else "Sold"
        return f"{direction} {abs(self.quantity)} shares of {self.symbol} at ${self.price:.2f}"


class Account(BaseModel):
    """
    A trader's full account: balance, holdings, transactions, and strategy.

    Usage:
        account = Account.get("Warren")
        account.buy_shares("AAPL", 10, "Strong earnings beat")
        account.sell_shares("TSLA", 5, "Overvalued P/E ratio")
    """
    name:     str
    balance:  float
    strategy: str
    holdings: dict[str, int]
    transactions: list[Transaction]
    portfolio_value_time_series: list[tuple[str, float]]

    @classmethod
    def get(cls, name: str) -> "Account":
        """
        Load account from DB, or create a fresh one if it doesn't exist.
        Always use this instead of constructing Account() directly.
        """
        fields = read_account(name.lower())
        if not fields:
            fields = {
                "name":     name.lower(),
                "balance":  INITIAL_BALANCE,
                "strategy": "",
                "holdings": {},
                "transactions": [],
                "portfolio_value_time_series": [],
            }
            write_account(name, fields)
        return cls(**fields)

    def save(self) -> None:
        """Persist the current state to SQLite."""
        write_account(self.name.lower(), self.model_dump())

    def reset(self, strategy: str) -> None:
        """Reset account to $10,000 with a new investment strategy."""
        self.balance = INITIAL_BALANCE
        self.strategy = strategy
        self.holdings = {}
        self.transactions = []
        self.portfolio_value_time_series = []
        self.save()

    # ------------------------------------------------------------------
    # Trading Operations
    # ------------------------------------------------------------------

    def buy_shares(self, symbol: str, quantity: int, rationale: str) -> str:
        """
        Buy `quantity` shares of `symbol` if sufficient funds are available.

        Raises:
            ValueError: If insufficient funds or unrecognized symbol (price = 0).
        """
        price = get_share_price(symbol)
        if price == 0:
            raise ValueError(f"Unrecognized or unsupported symbol: {symbol}")

        buy_price  = price * (1 + SPREAD)
        total_cost = buy_price * quantity

        if total_cost > self.balance:
            raise ValueError(
                f"Insufficient funds. Need ${total_cost:.2f}, have ${self.balance:.2f}"
            )

        self.holdings[symbol] = self.holdings.get(symbol, 0) + quantity

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.transactions.append(
            Transaction(symbol=symbol, quantity=quantity, price=buy_price,
                        timestamp=timestamp, rationale=rationale)
        )
        self.balance -= total_cost
        self.save()
        write_log(self.name, "account", f"Bought {quantity} of {symbol} @ ${buy_price:.2f}")
        return "Trade completed.\n" + self.report()

    def sell_shares(self, symbol: str, quantity: int, rationale: str) -> str:
        """
        Sell `quantity` shares of `symbol` if the agent holds enough shares.

        Raises:
            ValueError: If not enough shares are held.
        """
        if self.holdings.get(symbol, 0) < quantity:
            raise ValueError(
                f"Cannot sell {quantity} shares of {symbol}. "
                f"Currently holding {self.holdings.get(symbol, 0)}."
            )

        price       = get_share_price(symbol)
        sell_price  = price * (1 - SPREAD)
        total_proceeds = sell_price * quantity

        self.holdings[symbol] -= quantity
        if self.holdings[symbol] == 0:
            del self.holdings[symbol]

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.transactions.append(
            Transaction(symbol=symbol, quantity=-quantity, price=sell_price,
                        timestamp=timestamp, rationale=rationale)
        )
        self.balance += total_proceeds
        self.save()
        write_log(self.name, "account", f"Sold {quantity} of {symbol} @ ${sell_price:.2f}")
        return "Trade completed.\n" + self.report()

    # ------------------------------------------------------------------
    # Portfolio Calculations
    # ------------------------------------------------------------------

    def calculate_portfolio_value(self) -> float:
        """Total portfolio value = cash balance + market value of all holdings."""
        total = self.balance
        for symbol, quantity in self.holdings.items():
            total += get_share_price(symbol) * quantity
        return total

    def calculate_profit_loss(self, portfolio_value: float) -> float:
        """
        Profit/loss = current portfolio value minus initial starting balance.
        Simple metric: how much has the portfolio grown (or shrunk) from $10,000.
        """
        return portfolio_value - INITIAL_BALANCE

    def get_holdings(self) -> dict[str, int]:
        """Return current holdings as symbol -> quantity dict."""
        return self.holdings

    def list_transactions(self) -> list[dict]:
        """Return all transactions as a list of dicts (for display in UI)."""
        return [t.model_dump() for t in self.transactions]

    # ------------------------------------------------------------------
    # Reports & Strategy
    # ------------------------------------------------------------------

    def report(self) -> str:
        """
        Generate a full account report as JSON string.
        Also records a portfolio value snapshot for the time-series chart.
        """
        portfolio_value = self.calculate_portfolio_value()
        self.portfolio_value_time_series.append(
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), portfolio_value)
        )
        self.save()

        pnl  = self.calculate_profit_loss(portfolio_value)
        data = self.model_dump()
        data["total_portfolio_value"] = portfolio_value
        data["total_profit_loss"]     = pnl

        write_log(self.name, "account", "Account report generated")
        return json.dumps(data)

    def get_strategy(self) -> str:
        """Return this trader's investment strategy description."""
        write_log(self.name, "account", "Strategy retrieved")
        return self.strategy

    def change_strategy(self, strategy: str) -> str:
        """Allow the agent to evolve its own investment strategy over time."""
        self.strategy = strategy
        self.save()
        write_log(self.name, "account", "Strategy updated")
        return "Investment strategy updated successfully."
