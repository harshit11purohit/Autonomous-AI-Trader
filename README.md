# 🤖 Autonomous Trader

> A multi-agent AI trading simulation where 4 autonomous agents — each with a unique investment persona — independently research financial news, make decisions, and execute simulated stock trades.

⚠️ **For educational and portfolio purposes only. Not real financial advice. No real money involved.**

---

## 📌 What Is This Project?

Most trading bots follow hardcoded rules.  
This project explores whether **LLM-powered agents** can:

- Read and understand real-world financial news
- Make context-aware decisions based on a strategy
- Use tools (buy, sell, check price) **autonomously**
- Get smarter over time using **persistent memory**

4 AI traders run every 60 minutes, each managing a **simulated $10,000 portfolio** using real stock prices.

---

## 👥 The 4 Traders

| Trader | Inspired By | Strategy |
|--------|-------------|----------|
| 🟦 **Warren** | Warren Buffett | Value investing — buy undervalued quality stocks, hold long term |
| 🟥 **George** | George Soros | Aggressive macro trading — bold contrarian bets |
| 🟩 **Ray** | Ray Dalio | Systematic risk parity — diversified ETF-heavy portfolio |
| 🟨 **Cathie** | Cathie Wood | Disruptive innovation — crypto ETFs and tech |

Each trader starts with **$10,000 cash** and trades independently.

---

## 🏗️ Architecture

```
                        ┌─────────────────────┐
                        │      main.py         │
                        │  Scheduler runs      │
                        │  every 60 minutes    │
                        └──────────┬──────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼                    ▼
       ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
       │   Warren    │    │   George    │    │     Ray     │    │   Cathie    │
       │ Trader Agent│    │ Trader Agent│    │ Trader Agent│    │ Trader Agent│
       └──────┬──────┘    └──────┬──────┘    └──────┬──────┘    └──────┬──────┘
              │                  │                  │                  │
              └──────────────────┴──────────────────┴──────────────────┘
                                          │
                                          ▼
                              ┌───────────────────────┐
                              │     Trader Agent      │
                              │    (Decision Maker)   │
                              └───────────┬───────────┘
                    ┌──────────────────────┼──────────────────────┐
                    ▼                      ▼                      ▼
           ┌────────────────┐   ┌──────────────────┐   ┌──────────────────┐
           │ Researcher     │   │   Accounts MCP   │   │   Market MCP     │
           │ Agent (Tool)   │   │  buy/sell/balance│   │  stock prices    │
           └───────┬────────┘   └──────────────────┘   └──────────────────┘
      ┌────────────┼────────────┐
      ▼            ▼            ▼
┌──────────┐ ┌──────────┐ ┌──────────┐
│  Fetch   │ │DuckDuckGo│ │  Memory  │
│   MCP    │ │   MCP    │ │   MCP    │
│(articles)│ │ (search) │ │(knowledge│
│          │ │          │ │  graph)  │
└──────────┘ └──────────┘ └──────────┘
```

---

## 🔄 How One Trading Cycle Works

```
Every 60 minutes:

1. Scheduler fires           →  all 4 traders start simultaneously
        ↓
2. Read account state        →  balance, holdings, P&L from SQLite
        ↓
3. Read strategy             →  Warren = value, George = macro, etc.
        ↓
4. Call Researcher tool      →  "find news relevant to my strategy"
        ↓
5. Researcher searches web   →  DuckDuckGo + Fetch + checks memory
        ↓
6. Researcher returns summary→  "AAPL undervalued, KO dipped on news..."
        ↓
7. Check stock prices        →  real prices from Polygon.io
        ↓
8. Make decision             →  LLM reasons over all context
        ↓
9. Execute trades            →  buy_shares / sell_shares via MCP
        ↓
10. Send notification        →  push alert to phone (optional)
        ↓
11. Dashboard updates        →  Streamlit shows new trades and P&L
```

---

## 🧠 The 2 Agents Explained

### Trader Agent — The Decision Maker
- Reads its own account balance and holdings
- Calls the Researcher to get market news
- Checks live stock prices
- Decides what to buy or sell
- Executes trades via MCP tools
- Sends push notification after trading
- **Does NOT search the web itself**

### Researcher Agent — The Information Gatherer
- Receives a research query from the Trader
- Searches the web via DuckDuckGo
- Fetches full articles when needed
- Reads and writes its persistent memory
- Returns a clean research summary to the Trader
- **Does NOT make any trading decisions**

> The Researcher is not an independent agent — it only runs **when the Trader calls it as a tool**.

---

## 🛠️ Tech Stack

| Technology | Role in This Project |
|------------|---------------------|
| **Python 3.12** | Core language, async with asyncio |
| **OpenAI Agents SDK** | Multi-agent framework — agents, tools, tracing |
| **MCP / FastMCP** | Protocol exposing tools to agents as server processes |
| **OpenRouter (Gemma 3 27B)** | Free LLM powering both agents |
| **DuckDuckGo MCP** | Web search for Researcher (no API key needed) |
| **Streamlit** | Real-time dashboard UI |
| **Plotly** | Portfolio value over time charts |
| **Pydantic v2** | Account and Transaction data models |
| **SQLite** | Stores accounts, trades, logs, market cache |
| **Polygon.io API** | Real stock prices (free = end-of-day) |
| **Pushover API** | Phone push notifications (optional) |

---

## 📁 Project Structure

```
autonomous-trader/
│
├── app.py                        # Streamlit dashboard
├── main.py                       # Scheduler — runs all traders every N minutes
├── requirements.txt
├── .env.example
├── README.md
│
├── ai_agents/                    # Agent definitions
│   ├── trader_agent.py           # Main Trader agent (decision making)
│   ├── researcher_agent.py       # Researcher sub-agent (web research)
│   ├── prompts.py                # All system prompts and user messages
│   └── tracer.py                 # Custom tracing → SQLite activity log
│
├── mcp_servers/                  # MCP server implementations
│   ├── accounts_server.py        # buy / sell / balance / holdings tools
│   ├── market_server.py          # stock price lookup tool
│   └── notification_server.py   # push notification tool
│
├── mcp_client/                   # MCP client utilities
│   └── client.py                 # reads account resources before agent runs
│
├── services/                     # Business logic layer
│   ├── portfolio_service.py      # Account model, buy/sell logic
│   ├── market_service.py         # Polygon API + price caching
│   └── database.py               # SQLite read/write operations
│
├── config/
│   └── mcp_config.py             # All MCP server connection parameters
│
├── scripts/
│   └── reset_accounts.py         # Initialize all 4 trader accounts
│
└── tests/
    └── test_portfolio.py         # Unit tests for trading logic
```

---

## ⚙️ Setup & Run

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/autonomous-trader.git
cd autonomous-trader
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
# Required
OPENAI_API_KEY=sk-your-key-here
POLYGON_API_KEY=your-polygon-key
POLYGON_PLAN=free

# Optional
BRAVE_API_KEY=your-brave-key
PUSHOVER_USER=your-pushover-user
PUSHOVER_TOKEN=your-pushover-token

# Settings
RUN_EVERY_N_MINUTES=60
RUN_EVEN_WHEN_MARKET_CLOSED=false
```

### 4. Initialize trader accounts

```bash
python scripts/reset_accounts.py
```

### 5. Open two terminals

**Terminal 1 — Dashboard:**
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.

**Terminal 2 — Trading Agents:**
```bash
python main.py
```

### 6. For quick testing (run immediately)

```bash
# Linux / Mac
RUN_EVEN_WHEN_MARKET_CLOSED=true RUN_EVERY_N_MINUTES=1 python main.py

# Windows
set RUN_EVEN_WHEN_MARKET_CLOSED=true && set RUN_EVERY_N_MINUTES=1 && python main.py
```

### 7. Run tests

```bash
pytest tests/ -v
```

---

## 🖥️ Dashboard Features

- 📈 **Portfolio value chart** — tracks performance over time per trader
- 💰 **Live P&L** — profit/loss vs starting $10,000
- 📦 **Current holdings** — all stocks held with quantities
- 📋 **Transaction history** — every trade with agent's reasoning
- 🔴 **Live activity log** — watch the agent think in real time

---

## 💡 Key Concepts

### What is MCP?
MCP (Model Context Protocol) is like a **plugin system for AI agents**. Instead of hardcoding API calls inside the agent, tools are exposed as separate server processes. The agent sends a standard JSON message — it never touches the underlying code directly.

### What is Agent-as-Tool?
The Researcher agent is wrapped using `.as_tool()` and handed to the Trader as just another tool. When the Trader needs research, it calls the Researcher tool — a full agent session runs, and a summary is returned.

### What is Persistent Memory?
The Researcher uses a SQLite-backed knowledge graph per trader. It remembers companies, insights, and URLs across sessions — so it gets smarter over time without repeating research.

---

## 🔒 Important Notes

- ✅ Uses **real stock prices** from Polygon.io
- ❌ **No real money** — all buying/selling updates a SQLite database
- ❌ **Not connected** to any bank or brokerage account
- ⚠️ Do **not** use this for real trading decisions

---

## 🗺️ Future Improvements

- [ ] Connect to Alpaca API for real paper trading
- [ ] Add stop-loss and position size limits
- [ ] Backtesting module to evaluate strategies
- [ ] PostgreSQL for production-scale storage
- [ ] More trader personas with different strategies

---

## 📄 License

MIT — free to use for learning and portfolio purposes.

---

*Built to explore multi-agent AI systems, MCP tooling, and autonomous decision-making in a financial simulation context.*
