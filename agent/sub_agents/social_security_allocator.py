"""Agent 3: SocialSecurityAllocatorAgent — 4-factor $150k stabilization pool splitter."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

from agent.prompts import load_prompt
from agent.tools import allocate_council_stabilization_pool, trace_deep_supply_cascade

MODEL = os.getenv("ADK_MODEL", "gemini-3.8-flash")


def create_social_security_allocator_agent(model: str | None = None) -> LlmAgent:
    return LlmAgent(
        name="SocialSecurityAllocatorAgent",
        model=model or os.getenv("ADK_MODEL", "gemini-3.8-flash"),
        description=(
            "Splits the City Council stabilization pool ($150k default, interactive slider) across "
            "impacted upstream suppliers by stores supplied, employees at risk, ACS demographics, "
            "and Must-Have vs. Nice-to-Have essentiality while excluding multi-location corporate chains."
        ),
        instruction=load_prompt("social_security_allocator"),
        tools=[allocate_council_stabilization_pool, trace_deep_supply_cascade],
    )
