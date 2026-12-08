"""Agent 4: CouncilBriefingCoordinator (`root_agent`) for NYC-18 Track 3."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

from agent.mcp_bigquery import build_bigquery_mcp_toolset
from agent.prompts import load_prompt
from agent.sub_agents.closure_risk_scanner import create_closure_risk_scanner_agent
from agent.sub_agents.social_security_allocator import create_social_security_allocator_agent
from agent.sub_agents.upstream_cascade import create_upstream_cascade_agent
from agent.tools import (
    allocate_council_stabilization_pool,
    generate_council_grant_memo,
    get_local_economy_schema_summary,
    scan_90day_closing_stores,
    trace_deep_supply_cascade,
)

MODEL = os.getenv("ADK_MODEL", "gemini-3.8-flash")
ENABLE_BIGQUERY_MCP = os.getenv("ENABLE_BIGQUERY_MCP", "true").lower() == "true"


def build_root_agent(model: str | None = None, include_mcp: bool = ENABLE_BIGQUERY_MCP) -> LlmAgent:
    """Assembles the 4-agent ADK coordinator wired to BigQuery Built-in MCP + 3-Tier Cache."""
    resolved_model = model or os.getenv("ADK_MODEL", "gemini-3.8-flash")
    tools: list = [
        scan_90day_closing_stores,
        trace_deep_supply_cascade,
        allocate_council_stabilization_pool,
        generate_council_grant_memo,
        get_local_economy_schema_summary,
    ]
    if include_mcp:
        tools.append(build_bigquery_mcp_toolset())

    return LlmAgent(
        name="CouncilBriefingCoordinator",
        model=resolved_model,
        description=(
            "Mission Street Track 3 Supply-Chain Social Security coordinator orchestrating "
            "90-day closure scanning, deep LocalEconomy GQL traversal, 4-factor $150k allocation, "
            "and Friday City Council Grant Memo drafting."
        ),
        instruction=load_prompt("council_briefing_coordinator"),
        tools=tools,
        sub_agents=[
            create_closure_risk_scanner_agent(model=resolved_model, include_mcp=include_mcp),
            create_upstream_cascade_agent(model=resolved_model, include_mcp=include_mcp),
            create_social_security_allocator_agent(model=resolved_model),
        ],
    )


root_agent = build_root_agent()
