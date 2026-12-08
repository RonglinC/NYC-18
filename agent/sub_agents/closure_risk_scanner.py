"""Agent 1: ClosureRiskScannerAgent — identifies 90-day closing stores & City Impact Reasons."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

from agent.mcp_bigquery import build_bigquery_mcp_toolset
from agent.prompts import load_prompt
from agent.tools import get_local_economy_schema_summary, scan_90day_closing_stores

MODEL = os.getenv("ADK_MODEL", "gemini-3.8-flash")


def create_closure_risk_scanner_agent(model: str | None = None, include_mcp: bool = True) -> LlmAgent:
    tools: list = [scan_90day_closing_stores, get_local_economy_schema_summary]
    if include_mcp:
        tools.append(build_bigquery_mcp_toolset())
    return LlmAgent(
        name="ClosureRiskScannerAgent",
        model=model or os.getenv("ADK_MODEL", "gemini-3.8-flash"),
        description=(
            "Scans Mission Street LocalEconomy property graph and AI.FORECAST closure predictions "
            "to rank stores closing within 90 days and articulate each store's City Impact Reason."
        ),
        instruction=load_prompt("closure_risk_scanner"),
        tools=tools,
    )
