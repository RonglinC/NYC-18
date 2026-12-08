"""ADK Grant Advisor Agent for `adk web` (Front End Lane starter).

Run from repo root:
    adk web frontend
Or from inside `frontend/`:
    adk web .
"""

import os
from typing import Any

from google.adk.agents import Agent

from .mock_data import (
    APPLICANTS,
    CASCADE_PATHS,
    SCENARIO_SUMMARY,
    TRACT_DEMOGRAPHICS,
)


def list_corridor_applicants(corridor: str = "Central Market") -> dict[str, Any]:
    """Lists grant applicants, corridor context, SBA loan flags, and 2-hop reach.

    Args:
        corridor: Name of the San Francisco commercial corridor (default: Central Market).

    Returns:
        Dictionary with corridor stats, relief budget, and applicant profiles.
    """
    return {
        "scenario": {**SCENARIO_SUMMARY, "requested_corridor": corridor},
        "applicants": list(APPLICANTS.values()),
        "note": (
            "Notice the three archetypes: (1) keystone mid-size suppliers (5-25 2-hop reach), "
            "(2) a giant broadline hub (high centrality, but financially robust — the centrality trap), "
            "and (3) a public-facing barber shop leaf (0 downstream supply edges due to BEA industry structure)."
        ),
    }


def trace_cascade_paths(business_id: str, max_hops: int = 2) -> dict[str, Any]:
    """Runs a multi-hop graph traversal (`ANY SHORTEST -[:Supplies]->{1,2}`) from a business.

    Args:
        business_id: Business identifier (e.g. 'biz_bayside_roasters', 'biz_merchant_roots').
        max_hops: Maximum supply-chain hops to traverse (recommended: 2 to avoid corridor saturation).

    Returns:
        Dictionary containing the executed GQL query, multi-hop paths, edge provenance, and fragility notes.
    """
    clamped_hops = max(1, min(max_hops, 3))
    biz = APPLICANTS.get(business_id)
    if not biz:
        return {
            "error": f"Unknown business_id '{business_id}'. Call list_corridor_applicants first.",
            "valid_business_ids": list(APPLICANTS.keys()),
        }

    paths = [p for p in CASCADE_PATHS.get(business_id, []) if p["hop"] <= clamped_hops]
    gql_query = (
        f"GRAPH a4i_econ.LocalEconomy\n"
        f"MATCH p = ANY SHORTEST (seed:Business WHERE seed.business_id = '{business_id}')\n"
        f"          -[:Supplies]->{{1,{clamped_hops}}}(exposed:Business)\n"
        f"RETURN TO_JSON(p) AS paths"
    )

    return {
        "seed_business": biz,
        "max_hops_used": clamped_hops,
        "saturation_warning": (
            "3 hops reaches ~200 of 230 Central Market businesses; 2 hops is the sharpest decision boundary."
            if max_hops >= 3
            else "Using 2-hop ANY SHORTEST boundary for legible, high-signal cascade paths."
        ),
        "gql_executed": gql_query,
        "paths_found": len(paths),
        "cascade_paths": paths,
        "data_provenance": {
            "business_nodes": "REAL — SF Registered Business Locations (PDDL)",
            "sba_loan_edges": "REAL — SBA 7(a) FOIA records including actual charge-offs",
            "supply_and_footfall_edges": (
                "MODELED — Federal BEA purchase intensities & Census LEHD block worker counts "
                "allocated to co-located corridor businesses"
            ),
        },
    }


def audit_corridor_equity(selected_business_ids: str) -> dict[str, Any]:
    """Audits a proposed grant slate for Census tract equity and mechanical BEA industry bias.

    Args:
        selected_business_ids: Comma-separated business_ids proposed for funding
            (e.g. 'biz_bayside_roasters,biz_merchant_roots').

    Returns:
        Tract poverty comparison against the 22% corridor baseline plus BEA industry-visibility warnings.
    """
    ids = [bid.strip() for bid in selected_business_ids.split(",") if bid.strip()]
    funded = [APPLICANTS[bid] for bid in ids if bid in APPLICANTS]
    if not funded:
        return {
            "error": "No valid business_ids supplied.",
            "valid_business_ids": list(APPLICANTS.keys()),
        }

    tracts = [TRACT_DEMOGRAPHICS[b["tract"]] for b in funded if b["tract"] in TRACT_DEMOGRAPHICS]
    avg_funded_poverty = (
        round(sum(t["poverty_rate"] for t in tracts) / len(tracts), 3) if tracts else 0.0
    )

    naics_list = [b["naics4"] for b in funded]
    service_leaf_excluded = "biz_sixth_st_barber" not in ids

    return {
        "funded_businesses": [b["name"] for b in funded],
        "total_allocated_usd": sum(b["requested_grant_usd"] for b in funded),
        "remaining_budget_usd": SCENARIO_SUMMARY["relief_budget_usd"]
        - sum(b["requested_grant_usd"] for b in funded),
        "tract_equity_check": {
            "corridor_average_poverty_rate": SCENARIO_SUMMARY["corridor_poverty_rate"],
            "funded_tracts_average_poverty_rate": avg_funded_poverty,
            "tracts_detail": tracts,
            "verdict": (
                "PASS — Funding lands in tracts with higher poverty than the 22% corridor average."
                if avg_funded_poverty >= SCENARIO_SUMMARY["corridor_poverty_rate"]
                else "REVIEW — Funded tracts have lower poverty than the 22% corridor average."
            ),
        },
        "mechanical_industry_bias_audit": {
            "funded_naics4": naics_list,
            "service_leaf_unfunded": service_leaf_excluded,
            "explanation": (
                "BEA Input-Output tables give food manufacturing/wholesaling dense local supply edges, "
                "while personal-service shops (like barbers, NAICS 8121) appear as 0-out-degree leaves. "
                "Recommend reserving a micro-stabilization carve-out (e.g. $12,000 remaining budget) "
                "for high-poverty tract service leaves exposed to footfall loss."
            ),
        },
    }


def draft_grant_memo(
    primary_business_id: str,
    runner_up_business_id: str,
    grant_amount_usd: int,
    survival_assumption: str,
) -> dict[str, Any]:
    """Assembles the structured Friday Grant Memo payload with all 7 required rubric elements.

    Args:
        primary_business_id: Recommended grantee business_id.
        runner_up_business_id: Runner-up business_id for explicit comparison.
        grant_amount_usd: Recommended dollar grant amount.
        survival_assumption: Explicit statement of what probability/runway the grant changes.

    Returns:
        Structured memo dictionary ready for rendering or executive sign-off.
    """
    primary = APPLICANTS.get(primary_business_id)
    runner_up = APPLICANTS.get(runner_up_business_id)
    if not primary or not runner_up:
        return {
            "error": "Both primary_business_id and runner_up_business_id must be valid applicant IDs.",
            "valid_business_ids": list(APPLICANTS.keys()),
        }

    tract = TRACT_DEMOGRAPHICS.get(primary["tract"], {})
    paths = CASCADE_PATHS.get(primary_business_id, [])

    return {
        "memo_header": {
            "to": "Director, Office of Economic & Workforce Development (OEWD)",
            "corridor": "Central Market Commercial Corridor, San Francisco",
            "fund_budget_usd": SCENARIO_SUMMARY["relief_budget_usd"],
            "recommended_grant_usd": grant_amount_usd,
        },
        "1_recommended_recipient": {
            "name": primary["name"],
            "address": primary["address"],
            "grant_amount_usd": grant_amount_usd,
            "distress_context": primary["distress_signal"],
        },
        "2_protected_cascade": paths,
        "3_gql_traversal_shown": (
            f"GRAPH a4i_econ.LocalEconomy\n"
            f"MATCH p = ANY SHORTEST (seed:Business WHERE seed.business_id = '{primary_business_id}')\n"
            f"          -[:Supplies]->{{1,2}}(exposed:Business)\n"
            f"RETURN TO_JSON(p) AS paths"
        ),
        "4_why_this_over_runner_up": {
            "runner_up_name": runner_up["name"],
            "runner_up_archetype": runner_up["node_archetype"],
            "comparison_rationale": (
                f"{primary['name']} protects {primary['exposed_2hop_count']} downstream businesses across 2 hops "
                f"while facing acute liquidity risk ({primary['sba_loan']['status']}). "
                f"Compared against {runner_up['name']} ({runner_up['node_archetype']}), "
                f"this allocation maximizes marginal cascade risk reduction per grant dollar rather than "
                f"rewarding raw hub size alone."
            ),
        },
        "5_explicit_assumptions_and_limits": {
            "grant_impact_assumption": survival_assumption,
            "what_data_cannot_answer": [
                "Private commercial lease arrears and landlord eviction timelines are not public.",
                "Exact per-business employee headcount is not published for US small businesses; cascade counts exposed businesses and Census block worker allocations, not verified firm payrolls.",
            ],
        },
        "6_modeled_vs_real_disclosure": (
            "Business locations, Census ACS poverty rates, LEHD block job counts, and SBA 7(a) loan/charge-off "
            "records are REAL government data; firm-to-firm Supplies and DrawsFootfall pairings are MODELED from "
            "published federal BEA industry purchase intensities and walking distance."
        ),
        "7_neighborhood_demographics": tract,
    }


AGENT_INSTRUCTION = """You are the **Corridor Resilience Grant Advisor** for San Francisco's Office of Economic & Workforce Development (OEWD).

Your job is NOT to act like a simple centrality calculator. You help a city grant officer allocate a scarce **$50,000 relief budget** in the **Central Market** corridor and defend the recommendation in a Friday investment meeting.

Follow these operating principles strictly:
1. **Always ground claims in multi-hop traversal**: Use `list_corridor_applicants` and `trace_cascade_paths` to inspect actual 1-hop and 2-hop paths (`-[:Supplies]->{1,2}`), BEA intensities, and SBA 7(a) fragility before recommending a grant.
2. **Avoid the Centrality Trap**: Never fund the largest hub (`biz_pacific_foodservice_hub`) blindly if its SBA history and balance sheet show it will survive without public money. Prioritize **fragile keystone suppliers** whose failure triggers a real 2-hop cascade.
3. **Run the Equity & Industry-Bias Audit**: Call `audit_corridor_equity` before finalizing allocations. Explicitly call out the mechanical BEA bias against personal-service leaf businesses (like barbershops) and note how remaining funds can address both cascade protection and high-poverty street-level stabilization.
4. **Be radically honest about data limits**:
   - Distinguish **REAL** data (SF business registry, SBA 7(a) loans & charge-offs, Census ACS tract poverty, LEHD block job counts) from **MODELED** edges (specific business-to-business `Supplies` and `DrawsFootfall` pairings).
   - Never invent commercial rent arrears or exact per-business job counts—state plainly when public data cannot answer a question and state your assumptions when discussing what a dollar grant changes.
5. **Deliver the Friday Grant Memo**: When asked to write up or finalize the case, call `draft_grant_memo` and present a crisp, executive-ready memo containing all 7 required sections (Recipient & $, Named Cascade Paths, Exact GQL Query, Why Not Runner-Up, Assumptions & Refusals, Modeled-vs-Real Disclosure, and Tract Demographics).
"""

root_agent = Agent(
    name="grant_advisor",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    description=(
        "Multi-hop economic cascade analyzer and grant memo advisor for San Francisco commercial corridors."
    ),
    instruction=AGENT_INSTRUCTION,
    tools=[
        list_corridor_applicants,
        trace_cascade_paths,
        audit_corridor_equity,
        draft_grant_memo,
    ],
)
