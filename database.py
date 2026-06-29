"""
Database Service
================
Handles all SQLite read/write operations for the application.

Three tables:
  - accounts : Stores each trader's account state as JSON
  - logs     : Activity log for every agent action (shown in Streamlit UI)
  - market   : Cache for daily market price snapshots from Polygon

SQLite is zero-config, file-based, and perfect for a simulation project.
"""

import json
import sqlite3
from typing import Optional
from dotenv import load_dotenv

load_dotenv(override=True)

DB_PATH = "accounts.db"


def _get_conn() -> sqlite3.Connection:
    """Return a database connection using the current DB_PATH value.
    
    Using a function instead of a module-level constant allows tests
    to monkeypatch DB_PATH and have the change take effect immediately.
    """
    return sqlite3.connect(DB_PATH)


def _init_db() -> None:
    """Create tables if they don't already exist."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                name    TEXT PRIMARY KEY,
                account TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                name     TEXT,
                datetime DATETIME,
                type     TEXT,
                message  TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS market (
                date TEXT PRIMARY KEY,
                data TEXT
            )
        """)
        conn.commit()


# Initialize tables on import
_init_db()


# ------------------------------------------------------------------
# Account Operations
# ------------------------------------------------------------------

def write_account(name: str, account_dict: dict) -> None:
    """Save (or update) an account in the database."""
    json_data = json.dumps(account_dict)
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO accounts (name, account)
            VALUES (?, ?)
            ON CONFLICT(name) DO UPDATE SET account = excluded.account
        """, (name.lower(), json_data))
        conn.commit()


def read_account(name: str) -> Optional[dict]:
    """Load an account from the database. Returns None if not found."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT account FROM accounts WHERE name = ?", (name.lower(),))
        row = cursor.fetchone()
        return json.loads(row[0]) if row else None


# ------------------------------------------------------------------
# Logging Operations
# ------------------------------------------------------------------

def write_log(name: str, log_type: str, message: str) -> None:
    """Write an activity log entry visible in the Streamlit dashboard."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO logs (name, datetime, type, message)
            VALUES (?, datetime('now'), ?, ?)
        """, (name.lower(), log_type, message))
        conn.commit()


def read_log(name: str, last_n: int = 10) -> list:
    """Return the most recent log entries for a trader, oldest-first."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT datetime, type, message
            FROM logs
            WHERE name = ?
            ORDER BY datetime DESC
            LIMIT ?
        """, (name.lower(), last_n))
        rows = cursor.fetchall()
        return list(reversed(rows))


# ------------------------------------------------------------------
# Market Cache Operations
# ------------------------------------------------------------------

def write_market(date: str, data: dict) -> None:
    """Cache market prices for a given date string (YYYY-MM-DD)."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO market (date, data)
            VALUES (?, ?)
            ON CONFLICT(date) DO UPDATE SET data = excluded.data
        """, (date, json.dumps(data)))
        conn.commit()


def read_market(date: str) -> Optional[dict]:
    """Load cached market prices for a given date. Returns None if not cached."""
    with _get_conn() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT data FROM market WHERE date = ?", (date,))
        row = cursor.fetchone()
        return json.loads(row[0]) if row else None
