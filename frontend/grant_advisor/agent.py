"""ADK Grant Advisor Agent — Mission Street · Track 3 (Anchor Closure).

Supports both `adk web` (`/dev-ui/`) and the custom 2-View HITL Dashboard (`/`).
"""

import os
from typing import Any

from google.adk.agents import Agent

from .mock_data import (
    SCENARIO_SUMMARY,
    TRACT_DEMOGRAPHICS,
    build_grant_memo_contract,
    build_store_subgraph,
    score_and_allocate_stores,
)


def rank_anchor_exposed_stores(
    w_footfall: float = 30.0,
    w_supply: float = 35.0,
    w_sba: float = 15.0,
    w_equity: float = 20.0,
    equity_carveout: bool = True,
) -> dict[str, Any]:
    """Runs Layer 1–3 scoring across Mission Street stores exposed to the 16th St anchor closure.

    Args:
        w_footfall: Weight (0-100) for distance-decayed DrawsFootfall shock proximity.
        w_supply: Weight (0-100) for backward `<-[:Supplies]-` criticality & low substitutability.
        w_sba: Weight (0-100) for real SBA 7(a) fragility / charge-off risk.
        w_equity: Weight (0-100) for real ACS neighborhood poverty need (20 Mission St tracts).
        equity_carveout: Whether to reserve an equity carve-out for 0-supply-edge service leaves.

    Returns:
        Ranked Mission Street stores with priority scores, recommended $ grants, and dynamic reasoning.
    """
    return score_and_allocate_stores(
        w_footfall=w_footfall,
        w_supply=w_supply,
        w_sba=w_sba,
        w_equity=w_equity,
        equity_carveout=equity_carveout,
    )


def trace_anchor_closure_cascade(business_id: str, max_hops: int = 2) -> dict[str, Any]:
    """Runs the Track 3 bidirectional GQL traversal (`-[:DrawsFootfall]->` forward + `<-[:Supplies]-` backward).

    Args:
        business_id: Mission Street store ID (e.g. 'biz_la_palma_tortilleria', 'biz_el_farolito_lunch').
        max_hops: Maximum backward supply hops to traverse (recommended: 2).

    Returns:
        Subgraph nodes, edges, exact BigQuery GQL query, and per-node hidden business cases.
    """
    clamped = max(1, min(max_hops, 2))
    return build_store_subgraph(business_id, max_hops=clamped)


def audit_mission_equity(selected_business_ids: str) -> dict[str, Any]:
    """Audits proposed Mission Street grants against the 19% corridor poverty baseline and BEA industry bias.

    Args:
        selected_business_ids: Comma-separated business_ids proposed for funding.

    Returns:
        Tract poverty comparison across Mission Street's 20 tracts plus BEA personal-service bias warning.
    """
    alloc = score_and_allocate_stores()
    store_map = {s["business_id"]: s for s in alloc["stores"]}
    ids = [bid.strip() for bid in selected_business_ids.split(",") if bid.strip()]
    funded = [store_map[bid] for bid in ids if bid in store_map]
    if not funded:
        return {"error": "No valid Mission Street business_ids supplied.", "valid_ids": list(store_map.keys())}

    tracts = [TRACT_DEMOGRAPHICS[s["tract"]] for s in funded if s["tract"] in TRACT_DEMOGRAPHICS]
    avg_pov = round(sum(t["poverty_rate"] for t in tracts) / len(tracts), 3) if tracts else 0.0
    leaf_included = "biz_mission_barber_shop" in ids

    return {
        "corridor": SCENARIO_SUMMARY["corridor"],
        "funded_stores": [s["name"] for s in funded],
        "corridor_poverty_baseline": SCENARIO_SUMMARY["corridor_poverty_rate"],
        "funded_tracts_avg_poverty": avg_pov,
        "equity_verdict": (
            "PASS — Grants land in Mission Street tracts above the 19% corridor poverty average."
            if avg_pov >= SCENARIO_SUMMARY["corridor_poverty_rate"]
            else "REVIEW — Funded tracts are below the 19% corridor poverty average."
        ),
        "bea_bias_check": {
            "personal_service_leaf_funded": leaf_included,
            "note": (
                "BEA Input-Output tables create dense supply edges for food/manufacturing but near-zero "
                "edges for personal services (e.g. barbershops, NAICS 8121). Use the HITL Equity Carve-Out "
                "toggle to avoid starving street-level service shops hit by anchor footfall loss."
            ),
        },
    }


def generate_track3_grant_memo(
    primary_business_id: str,
    runner_up_business_id: str,
) -> dict[str, Any]:
    """Generates the shared Agent <-> UI Grant Memo JSON contract for Track 3 Anchor Closure.

    Args:
        primary_business_id: Primary recommended Mission Street grantee.
        runner_up_business_id: Runner-up store for explicit comparison.

    Returns:
        Structured Grant Memo JSON containing all 7 required rubric elements.
    """
    return build_grant_memo_contract(primary_business_id, runner_up_business_id)


AGENT_INSTRUCTION = """You are the **Mission Street Anchor-Closure Grant Advisor** (Track 3) for San Francisco's Office of Economic & Workforce Development (OEWD).

Scenario: A major Mission & 16th St employer block (1,650 real LEHD workers) just announced it is vacating in 90 days. Nobody has applied for relief yet—your job is **proactive discovery and $50,000 micro-grant allocation**.

Follow the 3-Layer architecture strictly:
1. **Layer 1 (Deterministic Graph)**: Trace **forward** along distance-decayed `-[:DrawsFootfall]->` to find exposed Mission Street storefronts, AND trace **backward** along `<-[:Supplies]-{1,2}` (against the supply arrow!) to uncover hidden upstream micro-producers (like La Palma Masa & Tortilla Co. and Mission Artisan Coffee Roasters) that are far from 16th St yet lose their core buyers.
2. **Layer 2 (Multi-Factor Judgment)**: Evaluate business type, supply-chain criticality, low substitutability, real SBA 7(a) loan/charge-off fragility, and real ACS tract poverty across Mission Street's 20 tracts. Reject the centrality trap (`biz_bay_broadline_supply`) when goods are substitutable and SBA loans are paid in full.
3. **Layer 3 (HITL & Equity Honesty)**: Explain how changing officer priority weights (`w_footfall`, `w_supply`, `w_sba`, `w_equity`, `equity_carveout`) shifts the recommendation. Always distinguish **REAL** data (SF registry, LEHD 1,650 jobs, ACS poverty, SBA 7(a) loans) from **MODELED** edges (distance-decayed `DrawsFootfall` and BEA `Supplies`), and never fabricate rent arrears or firm headcounts.
"""

root_agent = Agent(
    name="grant_advisor",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    description="Mission Street Track 3 Anchor Closure proactive discovery & HITL grant memo advisor.",
    instruction=AGENT_INSTRUCTION,
    tools=[
        rank_anchor_exposed_stores,
        trace_anchor_closure_cascade,
        audit_mission_equity,
        generate_track3_grant_memo,
    ],
)
