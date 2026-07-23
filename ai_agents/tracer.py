"""
Agent Tracer
============
Custom tracing processor that logs all agent activity to SQLite.

What is tracing?
----------------
The OpenAI Agents SDK automatically traces every action an agent takes:
  - When a new conversation starts (Trace)
  - When the LLM generates a response (Generation span)
  - When a tool is called (Function span)
  - When an MCP server is queried (MCP span)

We extend this system by adding a LogTracer that writes these events to
our SQLite database. The Streamlit UI then polls this table to show a
live activity feed for each trader.

How trace ID encodes the trader name:
  We create trace IDs in the format "trace_{name}0{random}" where the 0
  acts as a delimiter. The LogTracer extracts the trader name from this
  pattern to know which trader's log to write to.

  Example: trace_warren0abc123xyz → trader = "warren"
"""

import secrets
import string
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents import TracingProcessor, Trace, Span
from services.database import write_log

_ALPHANUM = string.ascii_lowercase + string.digits


def make_trace_id(trader_name: str) -> str:
    """
    Create a unique trace ID that encodes the trader's name.

    The format is: trace_{name}0{random_suffix}
    Total length after "trace_" is always 32 characters.
    The "0" acts as a delimiter — names can't contain digits by convention.

    Args:
        trader_name: Lowercase trader name (e.g., "warren")

    Returns:
        Trace ID string (e.g., "trace_warren0xk2m9p...")
    """
    tag = trader_name.lower() + "0"    # "0" is the delimiter
    pad_len = 32 - len(tag)
    random_suffix = "".join(secrets.choice(_ALPHANUM) for _ in range(pad_len))
    return f"trace_{tag}{random_suffix}"


def _extract_trader_name(trace_or_span: "Trace | Span") -> str | None:
    """
    Extract the trader name from a trace ID.

    Returns None if the trace ID doesn't follow our naming convention
    (e.g., it's a trace from another part of the system).

    Args:
        trace_or_span: A Trace or Span object from the agents SDK

    Returns:
        Trader name string, or None if not found
    """
    try:
        trace_id = trace_or_span.trace_id           # e.g., "trace_warren0abc..."
        name_part = trace_id.split("_")[1]           # e.g., "warren0abc..."
        if "0" in name_part:
            return name_part.split("0")[0]           # e.g., "warren"
    except (IndexError, AttributeError):
        pass
    return None


class LogTracer(TracingProcessor):
    """
    Custom tracing processor that writes agent activity to the SQLite log table.

    The Streamlit UI polls this table every 0.5 seconds to display a
    real-time activity feed showing what each trader is currently doing.

    Registered via: add_trace_processor(LogTracer())
    """

    def on_trace_start(self, trace: "Trace") -> None:
        name = _extract_trader_name(trace)
        if name:
            write_log(name, "trace", f"Session started: {trace.name}")

    def on_trace_end(self, trace: "Trace") -> None:
        name = _extract_trader_name(trace)
        if name:
            write_log(name, "trace", f"Session completed: {trace.name}")

    def on_span_start(self, span: "Span") -> None:
        name = _extract_trader_name(span)
        if not name:
            return

        message = "Started"
        if span.span_data:
            if span.span_data.type:
                message += f" {span.span_data.type}"
            if hasattr(span.span_data, "name") and span.span_data.name:
                message += f": {span.span_data.name}"
            if hasattr(span.span_data, "server") and span.span_data.server:
                message += f" [{span.span_data.server}]"
        if span.error:
            message += f" ⚠ {span.error}"

        span_type = span.span_data.type if span.span_data else "span"
        write_log(name, span_type, message)

    def on_span_end(self, span: "Span") -> None:
        name = _extract_trader_name(span)
        if not name:
            return

        message = "Completed"
        if span.span_data:
            if span.span_data.type:
                message += f" {span.span_data.type}"
            if hasattr(span.span_data, "name") and span.span_data.name:
                message += f": {span.span_data.name}"
            if hasattr(span.span_data, "server") and span.span_data.server:
                message += f" [{span.span_data.server}]"
        if span.error:
            message += f" ⚠ {span.error}"

        span_type = span.span_data.type if span.span_data else "span"
        write_log(name, span_type, message)

    def force_flush(self) -> None:
        """Required by TracingProcessor interface."""
        pass

    def shutdown(self) -> None:
        """Required by TracingProcessor interface."""
        pass
