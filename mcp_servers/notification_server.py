"""
Notification MCP Server
========================
Sends push notifications to your phone via the Pushover service.

The agent uses this to send a brief summary after completing its trades.
This is useful in a real monitoring scenario — you get a phone notification
every time your AI trader makes a move.

Pushover setup:
  1. Sign up at https://pushover.net
  2. Create an application to get PUSHOVER_TOKEN
  3. Your user key is PUSHOVER_USER
  4. Install the Pushover app on your phone

If Pushover credentials are not configured, the tool still works
but just prints the message instead of sending a notification.

Run this server with:
    uv run mcp_servers/notification_server.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import requests
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv(override=True)

pushover_user: str | None = os.getenv("PUSHOVER_USER")
pushover_token: str | None = os.getenv("PUSHOVER_TOKEN")
PUSHOVER_API_URL = "https://api.pushover.net/1/messages.json"

mcp = FastMCP("notification_server")


class NotificationArgs(BaseModel):
    """Arguments for the push notification tool."""
    message: str = Field(description="A brief message to send as a push notification")


@mcp.tool()
def send_notification(args: NotificationArgs) -> str:
    """
    Send a push notification to the configured device.

    The agent calls this after completing its trading session to provide
    a human-readable summary of what trades were made and why.

    Args:
        args.message: Brief summary message (keep under 200 characters)

    Returns:
        Confirmation string.
    """
    print(f"[NOTIFICATION] {args.message}")

    if pushover_user and pushover_token:
        try:
            payload = {
                "user": pushover_user,
                "token": pushover_token,
                "message": args.message,
            }
            response = requests.post(PUSHOVER_API_URL, data=payload, timeout=10)
            response.raise_for_status()
            return "Push notification sent successfully."
        except requests.RequestException as e:
            print(f"[WARNING] Could not send push notification: {e}")
            return f"Notification logged but delivery failed: {e}"
    else:
        return "Notification logged (no Pushover credentials configured)."


if __name__ == "__main__":
    mcp.run(transport="stdio")
