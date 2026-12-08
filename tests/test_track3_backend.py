"""Unit tests for 4-Factor Social Security Allocator, Essentiality Overrides, and 3-Tier Cache."""

from __future__ import annotations

from backend.allocator import allocate_stabilization_pool, normalize_essentiality
from backend.cache import ThreeTierCache, make_cache_key


def _sample_suppliers() -> list[dict]:
    return [
        {
            "id": "sup_med",
            "name": "SF Med Supply",
            "hop": 1,
            "parentId": "store_1",
            "naics4": "4242",
            "type": "Medical & Pharmacy",
            "tier": "MUST_HAVE",
            "estEmp": 20,
            "revLost90d": 60000,
            "revLossPct": 0.45,
            "jobsRisk": 12,
            "isChain": False,
            "demo": {"tract": "06075020800", "pov": 0.28, "lowInc": 0.30, "sen65": 0.20, "noCar": 0.44},
            "siblings": ["Clinic A", "Clinic B", "Clinic C", "Clinic D"],
        },
        {
            "id": "sup_liquor",
            "name": "Mikes Liquors",
            "hop": 1,
            "parentId": "store_1",
            "naics4": "4453",
            "type": "Food Manufacturing & Groceries",
            "tier": "MUST_HAVE",  # Should be overridden to NICE_TO_HAVE
            "estEmp": 10,
            "revLost90d": 50000,
            "revLossPct": 0.40,
            "jobsRisk": 6,
            "isChain": False,
            "demo": {"tract": "06075020800", "pov": 0.20, "lowInc": 0.20, "sen65": 0.14, "noCar": 0.30},
            "siblings": ["Bar A"],
        },
        {
            "id": "sup_fashion",
            "name": "Luxe Trim",
            "hop": 2,
            "parentId": "sup_med",
            "naics4": "4481",
            "type": "Luxury Fashion",
            "tier": "NICE_TO_HAVE",
            "estEmp": 6,
            "revLost90d": 30000,
            "revLossPct": 0.30,
            "jobsRisk": 3,
            "isChain": False,
            "demo": {"tract": "06075020700", "pov": 0.10, "lowInc": 0.12, "sen65": 0.08, "noCar": 0.20},
            "siblings": ["Boutique A"],
        },
        {
            "id": "sup_chain",
            "name": "National Broadline Corp",
            "hop": 1,
            "parentId": "store_1",
            "naics4": "4244",
            "type": "Wholesaler",
            "tier": "MUST_HAVE",
            "estEmp": 120,
            "revLost90d": 90000,
            "revLossPct": 0.05,
            "jobsRisk": 0,
            "isChain": True,
            "demo": {"tract": "06075020800", "pov": 0.25, "lowInc": 0.25, "sen65": 0.14, "noCar": 0.30},
            "siblings": ["S1", "S2", "S3", "S4", "S5", "S6"],
        },
    ]


def test_liquor_4453_override() -> None:
    tier, cat = normalize_essentiality("4453", "MUST_HAVE", "Food Manufacturing & Groceries")
    assert tier == "NICE_TO_HAVE"
    assert "Liquor" in cat


def test_allocator_budget_conservation_cap_and_chain_exclusion() -> None:
    res = allocate_stabilization_pool(_sample_suppliers(), budget_usd=100000)
    assert round(res["allocated_usd"] + res["remaining_usd"], 2) == 100000.0

    by_id = {s["id"]: s for s in res["scored"]}
    # Corporate chain MUST receive $0 and appear in excluded_chains
    assert by_id["sup_chain"]["payout"] == 0.0
    assert len(res["excluded_chains"]) == 1
    assert res["excluded_chains"][0]["business_id"] == "sup_chain"

    # Must-Have medical supplier beats both overridden liquor store and luxury fashion
    assert by_id["sup_med"]["payout"] > by_id["sup_liquor"]["payout"]
    assert by_id["sup_med"]["payout"] > by_id["sup_fashion"]["payout"]
    assert by_id["sup_liquor"]["tier"] == "NICE_TO_HAVE"

    # No supplier ever exceeds its 90-day lost revenue cap
    for s in res["scored"]:
        assert s["payout"] <= s["cap"] + 0.01

    assert res["equity_audit"]["zero_race_columns_verified"] is True


def test_allocator_150k_surplus_stays_in_reserve_when_all_capped() -> None:
    res = allocate_stabilization_pool(_sample_suppliers(), budget_usd=500000)
    # Eligible caps sum to 60k + 50k + 30k = 140k
    assert res["allocated_usd"] == 140000.0
    assert res["remaining_usd"] == 360000.0


def test_three_tier_memory_cache_hits_and_bypass() -> None:
    cache = ThreeTierCache(max_memory_items=4, enable_bq_persistence=False)
    key = make_cache_key("cascade", {"store_id": "abc", "hops": 5})

    val, status = cache.get(key, tier="L2")
    assert val is None and status == "MISS"

    cache.set(key, {"ok": True, "nodes": 12}, tier="L2", persist_bq=False)
    val2, status2 = cache.get(key, tier="L2")
    assert val2 == {"ok": True, "nodes": 12}
    assert status2 == "L2_MEM_HIT"

    val3, status3 = cache.get(key, tier="L2", force_refresh=True)
    assert val3 is None and status3 == "BYPASS"

    st = cache.status()
    assert st["stats"]["L2_mem_hits"] == 1
    assert st["stats"]["L2_misses"] == 1
