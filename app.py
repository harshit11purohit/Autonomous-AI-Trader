"""
Autonomous Trader — Streamlit Dashboard
========================================
Real-time dashboard for monitoring the AI trading simulation.

Features:
  - Portfolio value tracking with live charts
  - Current holdings display per trader
  - Transaction history with agent rationale
  - Live activity log showing what the agent is doing right now
  - Summary metrics: cash balance, P&L, portfolio value

How to run:
    streamlit run app.py

The dashboard auto-refreshes every 30 seconds to show latest data.
Use the manual "Refresh" button to update immediately.
"""

import sys
import os
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# Ensure project root is on sys.path so 'services' package resolves correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.portfolio_service import Account
from services.database import read_log

# ------------------------------------------------------------------
# Page Configuration
# ------------------------------------------------------------------

st.set_page_config(
    page_title="Autonomous Trader",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------------
# Custom CSS
# ------------------------------------------------------------------

st.markdown("""
<style>
    .trader-header {
        font-size: 1.4rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
    }
    .log-box {
        background: #12121f;
        border: 1px solid #313244;
        border-radius: 6px;
        padding: 10px;
        font-family: monospace;
        font-size: 0.75rem;
        height: 200px;
        overflow-y: auto;
    }
    #MainMenu { visibility: hidden; }
    footer     { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------
# Trader Configuration
# ------------------------------------------------------------------

TRADERS = [
    {"name": "Warren", "lastname": "Patience",  "style": "Value Investor"},
    {"name": "George", "lastname": "Bold",       "style": "Macro Trader"},
    {"name": "Ray",    "lastname": "Systematic", "style": "Risk Parity"},
    {"name": "Cathie", "lastname": "Crypto",     "style": "Innovation"},
]

LOG_COLORS = {
    "trace":      "#89b4fa",
    "account":    "#f38ba8",
    "agent":      "#89dceb",
    "function":   "#a6e3a1",
    "response":   "#cba6f7",
    "generation": "#f9e2af",
}


# ------------------------------------------------------------------
# Helper Functions
# ------------------------------------------------------------------

@st.cache_data(ttl=30)
def load_account(name: str) -> Account:
    """Load trader account from database (cached 30 seconds)."""
    return Account.get(name)


def get_portfolio_value(account: Account) -> float:
    """Total portfolio value: cash + market value of all holdings."""
    try:
        return account.calculate_portfolio_value()
    except Exception:
        return account.balance


def get_pnl(account: Account, portfolio_value: float) -> float:
    """Profit/loss vs starting balance."""
    try:
        return account.calculate_profit_loss(portfolio_value)
    except Exception:
        return 0.0


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


def get_holdings_df(account: Account) -> pd.DataFrame:
    """Convert holdings dict to a displayable DataFrame."""
    holdings = account.get_holdings()
    if not holdings:
        return pd.DataFrame(columns=["Symbol", "Shares"])
    return pd.DataFrame(
        [{"Symbol": symbol, "Shares": qty} for symbol, qty in holdings.items()]
    )


def get_transactions_df(account: Account) -> pd.DataFrame:
    """Convert transaction history to a displayable DataFrame."""
    txns = account.list_transactions()
    if not txns:
        return pd.DataFrame(
            columns=["Time", "Symbol", "Action", "Qty", "Price", "Rationale"]
        )
    df = pd.DataFrame(txns)
    df["Action"] = df["quantity"].apply(lambda q: "BUY" if q > 0 else "SELL")
    df["Qty"] = df["quantity"].abs()
    df = df.rename(columns={
        "timestamp": "Time",
        "symbol":    "Symbol",
        "price":     "Price",
        "rationale": "Rationale",
    })
    df["Price"] = df["Price"].apply(lambda p: f"${p:.2f}")
    return df[["Time", "Symbol", "Action", "Qty", "Price", "Rationale"]].tail(20)


def get_portfolio_chart(account: Account) -> "go.Figure | None":
    """Build a portfolio value over time line chart."""
    ts = account.portfolio_value_time_series
    if len(ts) < 2:
        return None

    df = pd.DataFrame(ts, columns=["datetime", "value"])
    df["datetime"] = pd.to_datetime(df["datetime"])

    fig = px.line(df, x="datetime", y="value", template="plotly_dark")
    fig.update_layout(
        height=220,
        margin=dict(l=40, r=10, t=10, b=40),
        xaxis_title=None,
        yaxis_title="Portfolio Value ($)",
        paper_bgcolor="#1e1e2e",
        plot_bgcolor="#12121f",
        xaxis=dict(tickformat="%m/%d %H:%M", tickangle=45, tickfont=dict(size=9)),
        yaxis=dict(tickformat="$,.0f", tickfont=dict(size=9)),
    )
    fig.update_traces(line=dict(color="#89b4fa", width=2))
    return fig


def get_recent_logs(name: str, n: int = 15) -> list:
    """Fetch recent activity logs for a trader."""
    try:
        return read_log(name, last_n=n)
    except Exception:
        return []


def render_log_entry(timestamp: str, log_type: str, message: str) -> str:
    """Format a single log entry as colored HTML."""
    color = LOG_COLORS.get(log_type, "#cdd6f4")
    short_ts = timestamp[11:19] if len(timestamp) > 10 else timestamp
    return (
        f"<span style='color:{color}'>"
        f"<b>{short_ts}</b> [{log_type}] {message}"
        f"</span><br>"
    )


# ------------------------------------------------------------------
# Sidebar
# ------------------------------------------------------------------

def render_sidebar() -> None:
    """Render the sidebar with overall summary and controls."""
    with st.sidebar:
        st.title("📈 Autonomous Trader")
        st.caption("AI-Powered Trading Simulation")
        st.divider()

        st.subheader("📊 Simulation Summary")
        total_value = 0.0
        for trader_info in TRADERS:
            try:
                acc = load_account(trader_info["name"])
                total_value += get_portfolio_value(acc)
            except Exception:
                pass

        st.metric("Combined Portfolio Value", format_currency(total_value))
        st.metric("Active Traders", len(TRADERS))
        st.divider()

        st.subheader("🔗 Quick Actions")
        if st.button("🔄 Refresh All Data", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

        st.divider()
        st.subheader("ℹ️ About")
        st.markdown("""
        Monitors 4 AI trading agents, each with a unique
        investment strategy inspired by legendary investors.

        Each agent:
        - Researches market news via web search
        - Makes buy/sell decisions autonomously
        - Executes trades and logs all activity

        **Stack:** Python · OpenAI Agents SDK · MCP · Streamlit
        """)


# ------------------------------------------------------------------
# Trader Card
# ------------------------------------------------------------------

def render_trader_card(trader_info: dict) -> None:
    """Render a complete trader card with metrics, chart, logs, and tables."""
    name     = trader_info["name"]
    lastname = trader_info["lastname"]
    style    = trader_info["style"]

    try:
        account = load_account(name)
    except Exception as e:
        st.error(f"Could not load account for {name}: {e}")
        return

    portfolio_value = get_portfolio_value(account)
    pnl = get_pnl(account, portfolio_value)
    pnl_prefix = "+" if pnl >= 0 else ""

    # Header
    st.markdown(
        f"<div class='trader-header'>"
        f"🤖 {name} "
        f"<span style='color:#888;font-size:0.9rem;'>{lastname} · {style}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # Key metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Portfolio Value", format_currency(portfolio_value))
    with col2:
        st.metric("Cash Balance", format_currency(account.balance))
    with col3:
        pnl_display = f"{pnl_prefix}{format_currency(pnl)}"
        st.metric("P&L", pnl_display)

    # Portfolio chart
    chart = get_portfolio_chart(account)
    if chart:
        st.plotly_chart(chart, use_container_width=True, config={"displayModeBar": False})
    else:
        st.caption("📈 Chart will appear after first completed trade session")

    # Activity log
    st.markdown("**🔴 Live Activity Log**")
    logs = get_recent_logs(name, n=12)
    if logs:
        log_html = "".join(
            render_log_entry(ts, log_type, msg)
            for ts, log_type, msg in logs
        )
        st.markdown(
            f"<div class='log-box'>{log_html}</div>",
            unsafe_allow_html=True,
        )
    else:
        st.caption("No activity yet. Run `python main.py` to start trading.")

    # Holdings table
    holdings_df = get_holdings_df(account)
    if not holdings_df.empty:
        st.markdown("**📦 Current Holdings**")
        st.dataframe(holdings_df, hide_index=True, use_container_width=True, height=150)

    # Recent transactions
    txns_df = get_transactions_df(account)
    if not txns_df.empty:
        st.markdown("**📋 Recent Transactions**")
        st.dataframe(txns_df, hide_index=True, use_container_width=True, height=200)
    else:
        st.caption("No transactions yet.")

    st.divider()


# ------------------------------------------------------------------
# Main App
# ------------------------------------------------------------------

def main() -> None:
    """Streamlit app entry point."""
    render_sidebar()

    st.title("🤖 Autonomous Trader Dashboard")
    st.caption(
        f"AI-powered trading simulation · "
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("💡 Traders run every 60 min (set in .env)")
    with c2:
        st.info("🔄 Cache refreshes every 30 seconds")
    with c3:
        st.info("📱 Phone alerts sent after each trade")

    st.divider()

    # 2×2 grid of trader cards
    row1_col1, row1_col2 = st.columns(2)
    row2_col1, row2_col2 = st.columns(2)
    columns = [row1_col1, row1_col2, row2_col1, row2_col2]

    for col, trader_info in zip(columns, TRADERS):
        with col:
            render_trader_card(trader_info)

    st.markdown(
        "<div style='text-align:center;color:#666;font-size:0.8rem;'>"
        "Press R to force-refresh · Or click 'Refresh All Data' in the sidebar"
        "</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
