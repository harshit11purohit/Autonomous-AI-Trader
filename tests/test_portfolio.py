"""
Tests for Portfolio Service and Database
=========================================
Unit tests for core trading logic.

Run with:
    pytest tests/ -v

All tests use a temporary SQLite database so they never
touch or corrupt your real accounts.db file.
"""

import os
import sys
import json
import pytest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------

@pytest.fixture(autouse=True)
def use_test_db(tmp_path, monkeypatch):
    """
    Point DB_PATH at a temp file for each test.
    
    We monkeypatch the module-level variable AND re-run _init_db()
    so the temp database is freshly created for each test.
    """
    test_db = str(tmp_path / "test.db")
    import services.database as db_module
    monkeypatch.setattr(db_module, "DB_PATH", test_db)
    db_module._init_db()
    yield test_db


@pytest.fixture
def mock_price():
    """Mock get_share_price to always return $100 (no API calls)."""
    with patch("services.portfolio_service.get_share_price", return_value=100.0):
        yield


@pytest.fixture
def account(mock_price):
    """Fresh account with $10,000 balance and a test strategy."""
    from services.portfolio_service import Account
    acc = Account.get("TestTrader")
    acc.reset("Test strategy")
    return acc


# ------------------------------------------------------------------
# Database Tests
# ------------------------------------------------------------------

class TestDatabase:

    def test_write_and_read_account(self):
        from services.database import write_account, read_account
        write_account("alice", {"name": "alice", "balance": 5000.0})
        result = read_account("alice")
        assert result is not None
        assert result["balance"] == 5000.0

    def test_read_missing_account_returns_none(self):
        from services.database import read_account
        assert read_account("nobody") is None

    def test_account_name_is_lowercased(self):
        from services.database import write_account, read_account
        write_account("WARREN", {"name": "warren", "balance": 100.0})
        assert read_account("warren") is not None
        assert read_account("WARREN") is not None   # both cases work

    def test_account_update(self):
        from services.database import write_account, read_account
        write_account("bob", {"balance": 100.0})
        write_account("bob", {"balance": 999.0})    # overwrite
        result = read_account("bob")
        assert result["balance"] == 999.0

    def test_write_and_read_log(self):
        from services.database import write_log, read_log
        write_log("trader1", "account", "Test message")
        logs = read_log("trader1", last_n=5)
        assert len(logs) == 1
        _, log_type, message = logs[0]
        assert log_type == "account"
        assert message == "Test message"

    def test_log_order_is_oldest_first(self):
        from services.database import write_log, read_log
        write_log("x", "t", "first")
        write_log("x", "t", "second")
        logs = read_log("x", last_n=10)
        assert logs[0][2] == "first"
        assert logs[1][2] == "second"

    def test_write_and_read_market(self):
        from services.database import write_market, read_market
        write_market("2024-01-15", {"AAPL": 150.0, "TSLA": 200.0})
        result = read_market("2024-01-15")
        assert result["AAPL"] == 150.0

    def test_read_missing_market_returns_none(self):
        from services.database import read_market
        assert read_market("1900-01-01") is None


# ------------------------------------------------------------------
# Account Model Tests
# ------------------------------------------------------------------

class TestAccount:

    def test_initial_balance(self, account):
        from services.portfolio_service import INITIAL_BALANCE
        assert account.balance == INITIAL_BALANCE

    def test_initial_holdings_empty(self, account):
        assert account.holdings == {}

    def test_buy_deducts_balance(self, account, mock_price):
        initial = account.balance
        account.buy_shares("AAPL", 10, "Test buy")
        # 10 shares * $100 * 1.002 spread = $1,002
        assert account.balance < initial
        assert account.balance == pytest.approx(initial - (100.0 * 1.002 * 10), abs=0.01)

    def test_buy_updates_holdings(self, account, mock_price):
        account.buy_shares("AAPL", 10, "Test")
        assert account.holdings.get("AAPL") == 10

    def test_buy_accumulates_holdings(self, account, mock_price):
        account.buy_shares("AAPL", 5, "First")
        account.buy_shares("AAPL", 3, "Second")
        assert account.holdings["AAPL"] == 8

    def test_sell_increases_balance(self, account, mock_price):
        account.buy_shares("AAPL", 10, "Buy")
        balance_after_buy = account.balance
        account.sell_shares("AAPL", 5, "Sell half")
        assert account.balance > balance_after_buy

    def test_sell_reduces_holdings(self, account, mock_price):
        account.buy_shares("AAPL", 10, "Buy")
        account.sell_shares("AAPL", 4, "Sell some")
        assert account.holdings["AAPL"] == 6

    def test_sell_all_removes_symbol(self, account, mock_price):
        account.buy_shares("AAPL", 5, "Buy")
        account.sell_shares("AAPL", 5, "Sell all")
        assert "AAPL" not in account.holdings

    def test_insufficient_funds_raises(self, account, mock_price):
        with pytest.raises(ValueError, match="Insufficient funds"):
            account.buy_shares("AAPL", 10_000, "Way too much")

    def test_sell_unowned_raises(self, account, mock_price):
        with pytest.raises(ValueError):
            account.sell_shares("AAPL", 5, "Don't own this")

    def test_sell_more_than_owned_raises(self, account, mock_price):
        account.buy_shares("AAPL", 3, "Buy 3")
        with pytest.raises(ValueError):
            account.sell_shares("AAPL", 10, "Sell 10")

    def test_unrecognized_symbol_raises(self, account):
        with patch("services.portfolio_service.get_share_price", return_value=0.0):
            with pytest.raises(ValueError, match="Unrecognized"):
                account.buy_shares("FAKE", 5, "Bad symbol")

    def test_portfolio_value_includes_holdings(self, account, mock_price):
        account.buy_shares("AAPL", 10, "Test")
        # cash left + 10 shares * $100
        expected = account.balance + (10 * 100.0)
        assert account.calculate_portfolio_value() == pytest.approx(expected, abs=1.0)

    def test_pnl_on_fresh_account_is_zero(self, account):
        pv = account.calculate_portfolio_value()
        assert account.calculate_profit_loss(pv) == pytest.approx(0.0, abs=0.01)

    def test_transaction_stores_rationale(self, account, mock_price):
        account.buy_shares("AAPL", 5, "Strong earnings beat")
        assert account.transactions[0].rationale == "Strong earnings beat"

    def test_transaction_count_grows(self, account, mock_price):
        assert len(account.transactions) == 0
        account.buy_shares("AAPL", 5, "Buy")
        account.sell_shares("AAPL", 2, "Sell")
        assert len(account.transactions) == 2

    def test_sell_transaction_has_negative_quantity(self, account, mock_price):
        account.buy_shares("AAPL", 5, "Buy")
        account.sell_shares("AAPL", 3, "Sell")
        sell_txn = account.transactions[1]
        assert sell_txn.quantity < 0

    def test_reset_clears_state(self, account, mock_price):
        from services.portfolio_service import INITIAL_BALANCE
        account.buy_shares("AAPL", 5, "Buy before reset")
        account.reset("New strategy")
        assert account.balance == INITIAL_BALANCE
        assert account.holdings == {}
        assert account.transactions == []
        assert account.strategy == "New strategy"

    def test_change_strategy(self, account):
        account.change_strategy("Value investing with ETFs")
        assert account.strategy == "Value investing with ETFs"

    def test_report_returns_valid_json(self, account, mock_price):
        report_str = account.report()
        report = json.loads(report_str)
        assert "balance" in report
        assert "holdings" in report
        assert "total_portfolio_value" in report
        assert "total_profit_loss" in report

    def test_persistence_across_get_calls(self, mock_price):
        """Changes to one Account object should persist when re-loaded."""
        from services.portfolio_service import Account
        acc1 = Account.get("PersistTest")
        acc1.reset("Test")
        acc1.buy_shares("TSLA", 3, "Persist test")

        acc2 = Account.get("PersistTest")
        assert acc2.holdings.get("TSLA") == 3
        assert len(acc2.transactions) == 1

    def test_multiple_symbols(self, account, mock_price):
        """Should handle multiple stock positions independently."""
        account.buy_shares("AAPL", 5, "Apple buy")
        account.buy_shares("TSLA", 3, "Tesla buy")
        account.buy_shares("NVDA", 2, "Nvidia buy")
        assert account.holdings["AAPL"] == 5
        assert account.holdings["TSLA"] == 3
        assert account.holdings["NVDA"] == 2
        # Sell one stock shouldn't affect others
        account.sell_shares("TSLA", 3, "Exit Tesla")
        assert "TSLA" not in account.holdings
        assert account.holdings["AAPL"] == 5
