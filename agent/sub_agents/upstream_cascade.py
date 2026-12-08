"""Agent 2: UpstreamCascadeAgent — deep backward GQL + dotted sibling-store discovery."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

from agent.mcp_bigquery import build_bigquery_mcp_toolset
from agent.prompts import load_prompt
from agent.tools import get_local_economy_schema_summary, trace_deep_supply_cascade

MODEL = os.getenv("ADK_MODEL", "gemini-3.8-flash")


def create_upstream_cascade_agent(model: str | None = None, include_mcp: bool = True) -> LlmAgent:
    tools: list = [trace_deep_supply_cascade, get_local_economy_schema_summary]
    if include_mcp:
        tools.append(build_bigquery_mcp_toolset())
    return LlmAgent(
        name="UpstreamCascadeAgent",
        model=model or os.getenv("ADK_MODEL", "gemini-3.8-flash"),
        description=(
            "Traverses GRAPH a4i_econ.LocalEconomy backward (<-[:Supplies]-{1,5}) till root suppliers, "
            "computes 90d revenue lost and supply-chain employees at risk, and maps dotted sibling stores."
        ),
        instruction=load_prompt("upstream_cascade"),
        tools=tools,
    )
