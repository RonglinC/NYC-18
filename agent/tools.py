"""ADK custom Python tools wrapping `LocalEconomy` GQL, 3-Tier Cache, and 4-Factor Allocator."""

from __future__ import annotations

import time
from typing import Any

from backend.allocator import allocate_stabilization_pool, log_grant_audit
from backend.cache import GLOBAL_CACHE, make_cache_key
from backend.gcp_auth import DEFAULT_BUDGET_USD
from backend.gql_service import (
    fetch_local_economy_schema,
    get_90day_closing_stores,
    get_store_deep_cascade,
)


def get_local_economy_schema_summary(force_refresh: bool = False) -> dict[str, Any]:
    """Returns L1-cached schema and DDL for `GRAPH a4i_econ.LocalEconomy`.

    Args:
        force_refresh: Set True to bypass the L1 schema cache and re-read BigQuery DDL.

    Returns:
        Dictionary containing graph name, 37 Business node properties, edge properties, and DDL.
    """
    return fetch_local_economy_schema(force_refresh=force_refresh)


def scan_90day_closing_stores(
    limit: int = 12,
    budget_usd: float = DEFAULT_BUDGET_USD,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Scans `GRAPH a4i_econ.LocalEconomy` + `v_corridor_closure_forecast` for 90-day closing stores.

    Args:
        limit: Number of highest-risk non-chain Mission Street stores to return (default: 12).
        budget_usd: Active City Council stabilization budget pool in USD (default: $150,000).
        force_refresh: Set True to bypass L2 cache and run a fresh BigQuery GQL query.

    Returns:
        Ranked list of closing Main Stores, each with its City Impact Reason and upstream reach.
    """
    return get_90day_closing_stores(
        limit=limit,
        budget_usd=budget_usd,
        force_refresh=force_refresh,
    )


def trace_deep_supply_cascade(
    store_id: str,
    max_hops: int = 5,
    budget_usd: float = DEFAULT_BUDGET_USD,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Traverses `GRAPH a4i_econ.LocalEconomy` backward (`<-[:Supplies]-{1,5}`) and forward for dotted siblings.

    Args:
        store_id: BigQuery `business_id` of the closing Main Store (e.g., `'1390337-05-251'`).
        max_hops: Maximum backward supply-chain hops toward root suppliers (1 to 5).
        budget_usd: Active City Council stabilization pool in USD (default: $150,000).
        force_refresh: Set True to bypass L2 cache and execute live BigQuery GQL.

    Returns:
        Deep acyclic upstream supplier list (with 90d revenue lost, employees at risk, and dotted
        sibling stores), solid/dotted edge list, executed GQL statements, and cache status.
    """
    return get_store_deep_cascade(
        store_id=store_id,
        max_hops=max_hops,
        budget_usd=budget_usd,
        force_refresh=force_refresh,
    )


def allocate_council_stabilization_pool(
    store_id: str,
    budget_usd: float = DEFAULT_BUDGET_USD,
    w_stores: float = 30.0,
    w_jobs: float = 30.0,
    w_demo: float = 25.0,
    w_rev: float = 15.0,
    must_have_mult: float = 1.75,
) -> dict[str, Any]:
    """Splits the City Council stabilization pool across a closing store's upstream suppliers.

    Uses the 4-factor formula: (# dotted sibling stores supplied, supply-chain employees at risk,
    ACS age/low-income demographics with zero race inputs, and Must-Have vs. Nice-to-Have tier),
    automatically excluding multi-location chains ($0) and capping payouts at 90d lost revenue.

    Args:
        store_id: Closing Main Store `business_id`.
        budget_usd: Total stabilization budget in USD ($25,000 to $500,000; default $150,000).
        w_stores: Weight for number of other active corridor stores supplied (default 30).
        w_jobs: Weight for supply-chain employees going out of business (default 30).
        w_demo: Weight for ACS tract vulnerability (default 25).
        w_rev: Weight for 90-day revenue loss severity (default 15).
        must_have_mult: Essentiality multiplier for Must-Have medical/food/grocery suppliers (default 1.75).

    Returns:
        Allocation slate, per-supplier factor breakdown, excluded corporate chains, and equity audit.
    """
    weights = {
        "wStores": {"e": w_stores > 0, "v": w_stores},
        "wJobs": {"e": w_jobs > 0, "v": w_jobs},
        "wDemo": {"e": w_demo > 0, "v": w_demo},
        "wRev": {"e": w_rev > 0, "v": w_rev},
        "mustMult": must_have_mult,
    }
    cascade = get_store_deep_cascade(
        store_id=store_id,
        max_hops=5,
        budget_usd=budget_usd,
        weights=weights,
    )
    if "error" in cascade:
        return cascade
    return {
        "store_id": store_id,
        "store_name": cascade["store"]["name"],
        "cache_status": cascade["cache_status"],
        "allocation": cascade["allocation"],
        "suppliers": cascade["store"]["suppliers"],
    }


def generate_council_grant_memo(
    store_id: str,
    budget_usd: float = DEFAULT_BUDGET_USD,
    w_stores: float = 30.0,
    w_jobs: float = 30.0,
    w_demo: float = 25.0,
    w_rev: float = 15.0,
    must_have_mult: float = 1.75,
    log_to_audit: bool = False,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Compiles the 7-part Friday City Council Grant Memo (L3 cached).

    Args:
        store_id: Closing Main Store `business_id`.
        budget_usd: Active City Council stabilization budget in USD (default $150,000).
        w_stores: Weight for dotted sibling stores supplied.
        w_jobs: Weight for supply-chain employees at risk.
        w_demo: Weight for ACS demographics (zero race inputs).
        w_rev: Weight for 90-day revenue loss severity.
        must_have_mult: Essentiality multiplier for Must-Have suppliers.
        log_to_audit: If True, logs this memo run into `a4i_econ.grant_recommendation_audit`.
        force_refresh: If True, bypasses L3 memo cache.

    Returns:
        Structured 7-part Friday Grant Memo with Markdown narrative, GQL provenance, and audit ID.
    """
    weights = {
        "wStores": {"e": w_stores > 0, "v": w_stores},
        "wJobs": {"e": w_jobs > 0, "v": w_jobs},
        "wDemo": {"e": w_demo > 0, "v": w_demo},
        "wRev": {"e": w_rev > 0, "v": w_rev},
        "mustMult": must_have_mult,
    }
    memo_key = make_cache_key(
        "memo",
        {"store_id": store_id, "budget_usd": budget_usd, "weights": weights},
    )
    t0 = time.perf_counter()
    cached, status = GLOBAL_CACHE.get(memo_key, tier="L3", force_refresh=force_refresh)
    if cached is not None and not log_to_audit:
        return {
            **cached,
            "cache_status": status,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    cascade = get_store_deep_cascade(
        store_id=store_id,
        max_hops=5,
        budget_usd=budget_usd,
        weights=weights,
        force_refresh=force_refresh,
    )
    if "error" in cascade:
        return cascade

    store = cascade["store"]
    suppliers = store["suppliers"]
    alloc = cascade["allocation"]
    funded = [s for s in suppliers if float(s.get("payout") or 0) > 0]
    lead = funded[0] if funded else (suppliers[0] if suppliers else None)
    runner_up = funded[1] if len(funded) > 1 else lead

    audit_id = log_grant_audit(store, {**alloc, "scored": suppliers}) if log_to_audit else None

    lead_line = (
        f"**{lead['name']}** — **${lead['payout']:,.0f}** (Hop {lead['hop']}, `{lead['tier']}`), "
        f"protecting **{lead['jobsRisk']} supply-chain jobs** and **{lead['siblingsCount']} dotted-line sibling stores** "
        f"({', '.join(lead['siblings'][:4]) or 'none'})."
        if lead
        else "No eligible upstream suppliers identified."
    )
    runner_line = (
        f"**{runner_up['name']}** — **${runner_up['payout']:,.0f}** (Hop {runner_up['hop']}, "
        f"`{runner_up['tier']}`, {runner_up['jobsRisk']} jobs, {runner_up['siblingsCount']} dotted stores)."
        if runner_up and runner_up is not lead
        else "Single eligible supplier in chain."
    )
    excluded_names = ", ".join(c["name"] for c in alloc.get("excluded_chains") or []) or "None in this chain"
    total_jobs = sum(int(s.get("jobsRisk") or 0) for s in suppliers)
    total_rev = sum(float(s.get("revLost90d") or 0) for s in suppliers)
    eq = alloc["equity_audit"]

    memo_markdown = (
        f"### Friday City Council Stabilization Brief — {store['name']}\n\n"
        f"**1. Closing Store Trigger & City Impact:** {store['name']} ({store['address']}) — "
        f"projected closure in **{store['days']} days** ({int(store['prob'] * 100)}% risk; {store['trigger']}). "
        f"{store['cityReason']}\n\n"
        f"**2. Stabilization Pool Summary:** Allocated **${alloc['allocated_usd']:,.0f}** of "
        f"**${alloc['budget_usd']:,.0f}** pool (**${alloc['remaining_usd']:,.0f}** reserve retained) "
        f"across **{len(funded)}** eligible upstream suppliers (90-day loss cap enforced).\n\n"
        f"**3. Lead Award (#1) vs. Runner-Up (#2):**\n"
        f"- **Lead:** {lead_line}\n"
        f"- **Runner-Up:** {runner_line}\n"
        f"- **Corporate Chains Excluded ($0 — Centrality Trap Guard):** {excluded_names}\n\n"
        f"**4. Deep Upstream Traversal (`GRAPH a4i_econ.LocalEconomy`):** Traversed **{cascade['max_hops_reached']} hops** "
        f"backward (`<-[:Supplies]-`) covering **{len(suppliers)}** upstream suppliers, **${total_rev:,.0f}** in "
        f"propagated 90-day revenue loss, and **{total_jobs} supply-chain employees at risk**.\n\n"
        f"**5. Survival Assumption:** Grants bridge modeled 90-day revenue shortfalls to **raise supplier survival probability**; "
        f"they do not guarantee survival. Adjusting the budget slider shifts payouts proportionally within each supplier's 90-day loss cap.\n\n"
        f"**6. Honest Data Provenance:** **REAL:** SF Registered Business Locations (PDDL), SBA 7(a) FOIA loans & charge-offs, "
        f"Census LEHD workplace job counts, and ACS census-tract poverty/assistance/no-vehicle rates (zero race inputs). "
        f"**MODELED:** BEA pairwise supply pairings, LEHD footfall allocation, and NAICS-calibrated revenue/employee proxies.\n\n"
        f"**7. Equity & BEA Bias Audit:** Funded tracts average **{eq['avg_funded_poverty_rate'] * 100:.1f}%** poverty "
        f"({eq['verdict']}). {eq['bea_bias_note']}"
    )

    result = {
        "store_id": store_id,
        "store_name": store["name"],
        "budget_usd": alloc["budget_usd"],
        "allocated_usd": alloc["allocated_usd"],
        "remaining_usd": alloc["remaining_usd"],
        "lead_award": lead,
        "runner_up_award": runner_up,
        "excluded_chains": alloc["excluded_chains"],
        "equity_audit": eq,
        "gql_queries": cascade["gql_queries"],
        "audit_recommendation_id": audit_id,
        "memo_markdown": memo_markdown,
    }
    GLOBAL_CACHE.set(memo_key, result, tier="L3", persist_bq=True)
    return {
        **result,
        "cache_status": "L3_LIVE_SYNTHESIS",
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
