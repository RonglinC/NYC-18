"""Tests verifying all 4 standalone ADK prompts and the 4-agent hierarchy."""

from __future__ import annotations

from agent.agent import build_root_agent
from agent.prompts import list_prompt_files, load_prompt


def test_all_four_prompt_files_exist_and_contain_guardrails() -> None:
    files = list_prompt_files()
    expected = {
        "closure_risk_scanner",
        "upstream_cascade",
        "social_security_allocator",
        "council_briefing_coordinator",
    }
    assert expected.issubset(set(files.keys()))

    for name in expected:
        text = load_prompt(name)
        assert len(text) > 200, f"Prompt {name} looks too short"

    assert "LocalEconomy" in load_prompt("closure_risk_scanner")
    assert "FILTER s.business_id != c.business_id" in load_prompt("upstream_cascade")
    assert "4453" in load_prompt("social_security_allocator")
    assert "REAL" in load_prompt("council_briefing_coordinator")
    assert "MODELED" in load_prompt("council_briefing_coordinator")


def test_four_agent_adk_hierarchy_builds_cleanly() -> None:
    coord = build_root_agent(include_mcp=True)
    assert coord.name == "CouncilBriefingCoordinator"
    sub_names = [sa.name for sa in coord.sub_agents]
    assert sub_names == [
        "ClosureRiskScannerAgent",
        "UpstreamCascadeAgent",
        "SocialSecurityAllocatorAgent",
    ]
    # Verify BigQuery Built-in MCP McpToolset is attached to coordinator and GQL sub-agents
    assert any(type(t).__name__ == "McpToolset" for t in coord.tools)
    assert any(type(t).__name__ == "McpToolset" for t in coord.sub_agents[0].tools)
    assert any(type(t).__name__ == "McpToolset" for t in coord.sub_agents[1].tools)
