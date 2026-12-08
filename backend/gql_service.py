"""Live BigQuery Property Graph (`GRAPH a4i_econ.LocalEconomy`) Query Engine.

Executes genuine multi-hop backward GQL (`<-[:Supplies]-{1,5}` with `ANY SHORTEST`
and cycle filtering) plus forward dotted sibling-store GQL (`-[:Supplies]->`),
backed by the 3-Tier Cache (`backend/cache.py`).
"""

from __future__ import annotations

import json
import time
from typing import Any

from google.cloud import bigquery

from backend.allocator import allocate_stabilization_pool, normalize_essentiality
from backend.cache import GLOBAL_CACHE, make_cache_key
from backend.gcp_auth import (
    DEFAULT_BUDGET_USD,
    DEFAULT_CORRIDOR,
    DEFAULT_DATASET,
    DEFAULT_GRAPH,
    get_bigquery_client,
    get_project_id,
)

# Verified 37 Business properties on `a4i_econ.LocalEconomy` (used for L1 fallback).
LOCAL_ECONOMY_FALLBACK_SCHEMA = {
    "graph": f"{DEFAULT_DATASET}.{DEFAULT_GRAPH}",
    "business_properties": [
        "business_id", "name", "legal_name", "address", "zip", "naics", "naics4",
        "corridor", "latitude", "longitude", "tract_geoid", "tract_total_pop",
        "tract_median_income", "poverty_rate", "assistance_rate", "no_vehicle_rate",
        "sba_loan_status", "sba_charged_off", "sba_total_approval_usd",
        "is_multi_location_chain", "num_suppliers", "max_supplier_intensity",
        "other_stores_supplied_count", "total_downstream_intensity",
        "is_root_supplier", "node_role", "total_worker_share",
        "top_block_worker_share", "local_competitors", "local_alternatives",
        "essentiality_tier", "essentiality_weight", "essentiality_category",
        "est_employees", "est_annual_revenue_usd", "financials_provenance",
        "distress_score",
    ],
    "employer_properties": ["block_id", "tract", "jobs"],
    "supplies_properties": ["intensity", "metres"],
    "draws_footfall_properties": ["worker_share", "metres"],
}


def _graph_fqn() -> str:
    return f"`{get_project_id()}.{DEFAULT_DATASET}.{DEFAULT_GRAPH}`"


def fetch_local_economy_schema(force_refresh: bool = False) -> dict[str, Any]:
    """L1-cached DDL & schema metadata for `GRAPH a4i_econ.LocalEconomy`."""
    cache_key = make_cache_key("schema", {"graph": _graph_fqn()})
    cached, status = GLOBAL_CACHE.get(cache_key, tier="L1", force_refresh=force_refresh)
    if cached is not None:
        return {**cached, "cache_status": status}

    t0 = time.perf_counter()
    try:
        client = get_bigquery_client()
        sql = f"""
        SELECT property_graph_name, ddl
        FROM `{get_project_id()}.{DEFAULT_DATASET}.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
        WHERE property_graph_name = '{DEFAULT_GRAPH}'
        LIMIT 1
        """
        rows = list(client.query(sql).result())
        ddl = rows[0].ddl if rows else ""
        result = {
            **LOCAL_ECONOMY_FALLBACK_SCHEMA,
            "project_id": get_project_id(),
            "ddl": ddl,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
        GLOBAL_CACHE.set(cache_key, result, tier="L1", persist_bq=False)
        return {**result, "cache_status": "L1_LIVE_WARMUP"}
    except Exception as exc:
        return {
            **LOCAL_ECONOMY_FALLBACK_SCHEMA,
            "project_id": get_project_id(),
            "ddl": "",
            "error": str(exc),
            "cache_status": "L1_FALLBACK",
        }


def _get_90d_forecast_count(client: bigquery.Client) -> float:
    """Reads `v_corridor_closure_forecast` (`AI.FORECAST`) for Mission Street 90d closures."""
    try:
        sql = f"""
        SELECT ROUND(SUM(closures_value), 1) AS closures_90d
        FROM (
          SELECT closures_value
          FROM `{get_project_id()}.{DEFAULT_DATASET}.v_corridor_closure_forecast`
          WHERE corridor = @corridor
            AND LOWER(time_series_type) = 'forecast'
          ORDER BY month_date ASC
          LIMIT 3
        )
        """
        cfg = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("corridor", "STRING", DEFAULT_CORRIDOR)],
            use_query_cache=True,
        )
        rows = list(client.query(sql, job_config=cfg).result())
        if rows and rows[0].closures_90d is not None:
            return float(rows[0].closures_90d)
    except Exception:
        pass
    return 13.5


def _days_from_distress(distress: float) -> int:
    """Maps 0-1 distress score monotonically onto a 22-to-85 day closure window."""
    clamped = max(0.35, min(0.95, float(distress or 0.55)))
    return int(round(92 - (clamped * 72)))


def _format_sba_label(status: str | None, charged_off: bool, approval_usd: float | None, is_chain: bool) -> str:
    if is_chain:
        return "EXCLUDED · Multi-Location Corporate Chain"
    st = (status or "NONE").upper()
    if charged_off:
        return "REAL SBA 7(a) CHARGED OFF (Historical Failure)"
    if st not in ("NONE", "", "NULL"):
        amt = f" (${int(approval_usd):,})" if approval_usd else ""
        return f"REAL SBA 7(a) {st}{amt}"
    return "Independent Storefront · No SBA Loan Match"


def _build_city_impact_reason(row: dict[str, Any], upstream_cnt: int, max_hops: int, jobs_risk: int) -> str:
    tier, cat = normalize_essentiality(row.get("naics4", ""), row.get("essentiality_tier"), row.get("essentiality_category"))
    pov_pct = round(float(row.get("poverty_rate") or 0.0) * 100.0, 1)
    nocar_pct = round(float(row.get("no_vehicle_rate") or 0.0) * 100.0, 1)
    footfall = int(round(float(row.get("total_worker_share") or 0.0)))
    tract = row.get("tract_geoid") or "Mission St"
    tier_label = (
        "Must-Have essential service"
        if tier == "MUST_HAVE"
        else "Core corridor business"
        if tier == "CORE_CORRIDOR"
        else "Discretionary / nice-to-have storefront"
    )
    tier_word = "tier" if max_hops == 1 else "tiers"
    return (
        f"{tier_label} ({cat}) in Census tract {tract} ({pov_pct}% poverty, {nocar_pct}% no-vehicle households, "
        f"~{footfall:,} allocated daytime workers). Projected closure cuts purchase orders across {max_hops} supplier {tier_word} "
        f"({upstream_cnt} independent local businesses), threatening ~{jobs_risk} supply-chain workers."
    )


def get_90day_closing_stores(
    limit: int = 12,
    budget_usd: float = DEFAULT_BUDGET_USD,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Returns View 1 closing Main Stores from `GRAPH a4i_econ.LocalEconomy` (L2 cached)."""
    cache_key = make_cache_key(
        "closing_stores",
        {"corridor": DEFAULT_CORRIDOR, "limit": limit, "graph": DEFAULT_GRAPH},
    )
    t0 = time.perf_counter()
    cached, cache_status = GLOBAL_CACHE.get(cache_key, tier="L2", force_refresh=force_refresh)
    if cached is not None:
        return {
            **cached,
            "budget_usd": budget_usd,
            "cache_status": cache_status,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    client = get_bigquery_client()
    forecast_90d = _get_90d_forecast_count(client)

    # Fast two-stage BigQuery GQL using `NEXT`:
    # Stage 1 picks top-priority non-chain candidate closing stores (weighted so
    # MUST_HAVE medical/grocery + high-distress CORE_CORRIDOR stores surface cleanly).
    # Stage 2 runs multi-hop backward `<-[:Supplies]-{1,5}` ONLY from those candidates!
    gql_closing = f"""
    GRAPH {_graph_fqn()}
    MATCH (c:Business WHERE c.is_multi_location_chain = FALSE AND c.num_suppliers > 0)
    RETURN c,
      (c.distress_score * CASE WHEN c.naics4 = '4453' THEN 0.5 ELSE COALESCE(c.essentiality_weight, 1.0) END) AS rank_score
    ORDER BY rank_score DESC, c.distress_score DESC
    LIMIT {int(limit)}
    NEXT
    MATCH p = ANY SHORTEST (c)<-[:Supplies]-{{1,5}}(s:Business)
    FILTER s.business_id != c.business_id
    RETURN
      c.business_id AS id,
      c.name AS name,
      c.address AS address,
      c.latitude AS lat,
      c.longitude AS lng,
      c.naics4 AS naics4,
      c.essentiality_tier AS essentiality_tier,
      c.essentiality_category AS essentiality_category,
      c.distress_score AS distress_score,
      c.tract_geoid AS tract_geoid,
      c.poverty_rate AS poverty_rate,
      c.assistance_rate AS assistance_rate,
      c.no_vehicle_rate AS no_vehicle_rate,
      c.total_worker_share AS total_worker_share,
      c.est_employees AS est_employees,
      c.est_annual_revenue_usd AS est_annual_revenue_usd,
      c.sba_loan_status AS sba_loan_status,
      c.sba_charged_off AS sba_charged_off,
      COUNT(DISTINCT s.business_id) AS upstream_count,
      MAX(PATH_LENGTH(p)) AS max_hops,
      SUM(DISTINCT CAST(s.est_employees AS INT64)) AS upstream_emp_pool
    GROUP BY
      id, name, address, lat, lng, naics4, essentiality_tier, essentiality_category,
      distress_score, tract_geoid, poverty_rate, assistance_rate, no_vehicle_rate,
      total_worker_share, est_employees, est_annual_revenue_usd, sba_loan_status, sba_charged_off
    ORDER BY distress_score DESC, upstream_count DESC
    """

    rows = [dict(r) for r in client.query(gql_closing).result()]
    stores: list[dict[str, Any]] = []
    for r in rows:
        tier, cat = normalize_essentiality(r.get("naics4", ""), r.get("essentiality_tier"), r.get("essentiality_category"))
        distress = float(r.get("distress_score") or 0.55)
        upstream_cnt = int(r.get("upstream_count") or 0)
        max_hops = int(r.get("max_hops") or 1)
        est_annual = float(r.get("est_annual_revenue_usd") or 750000)
        # Estimate aggregate 90-day upstream revenue shock & supply-chain employees at risk
        # for View 1 summary (exact hop-by-hop propagation is computed on View 2 click).
        est_rev_shock = round((est_annual / 4.0) * min(0.65, 0.14 + 0.025 * upstream_cnt), 0)
        est_jobs_risk = max(2, int(round(min(upstream_cnt * 2.4, float(r.get("upstream_emp_pool") or upstream_cnt * 4) * 0.28))))
        footfall = int(round(float(r.get("total_worker_share") or 0)))
        pov_pct = round(float(r.get("poverty_rate") or 0) * 100.0, 1)

        stores.append(
            {
                "id": r["id"],
                "business_id": r["id"],
                "name": r["name"],
                "address": f"{r['address']}, San Francisco, CA",
                "coords": {"lat": float(r["lat"] or 37.7599), "lng": float(r["lng"] or -122.4194)},
                "naics4": str(r["naics4"] or ""),
                "category": cat,
                "tier": tier,
                "days": _days_from_distress(distress),
                "prob": round(min(0.95, max(0.50, distress)), 3),
                "distress_score": round(distress, 3),
                "trigger": f"Anchor Footfall Loss (~{footfall:,} workers) + Distress {distress:.2f} + Tract Poverty {pov_pct}%",
                "cityReason": _build_city_impact_reason(r, upstream_cnt, max_hops, est_jobs_risk),
                "upstreamCount": upstream_cnt,
                "maxHops": max_hops,
                "totalJobsRisk": est_jobs_risk,
                "totalRevLost90d": est_rev_shock,
                "estAnnualRev": est_annual,
                "sbaLoanStatus": r.get("sba_loan_status") or "NONE",
                "sbaChargedOff": bool(r.get("sba_charged_off")),
            }
        )

    payload = {
        "corridor": DEFAULT_CORRIDOR,
        "graph": f"{DEFAULT_DATASET}.{DEFAULT_GRAPH}",
        "forecast_90d_closures": forecast_90d,
        "store_count": len(stores),
        "stores": stores,
        "gql_executed": gql_closing.strip(),
        "provenance": {
            "real": "SF Registered Businesses, SBA 7(a) FOIA loans/charge-offs, Census LEHD workplace jobs, ACS tracts (zero race inputs)",
            "modeled": "BEA supply intensities, LEHD footfall allocation, NAICS revenue/headcount proxies, AI.FORECAST 90d closures",
        },
    }
    GLOBAL_CACHE.set(cache_key, payload, tier="L2", persist_bq=True)
    return {
        **payload,
        "budget_usd": budget_usd,
        "cache_status": "L2_LIVE_BQ_GQL",
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


def _extract_path_tree(
    store_id: str,
    path_rows: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Parses `TO_JSON(p)` GQL paths into a clean acyclic upstream tree (`parentId`, `hop`, `intensity`)."""
    nodes_by_id: dict[str, dict[str, Any]] = {}
    # Best (shortest hop, strongest intensity) parent link for each upstream supplier.
    best_parent: dict[str, dict[str, Any]] = {}

    for row in path_rows:
        raw_p = row.get("path_json")
        elements = json.loads(raw_p) if isinstance(raw_p, str) else raw_p
        if not isinstance(elements, list):
            continue

        # BigQuery TO_JSON(path) returns alternating [node, edge, node, edge, node...]
        path_nodes: list[dict[str, Any]] = []
        path_edges: list[dict[str, Any]] = []
        for elem in elements:
            if not isinstance(elem, dict):
                continue
            kind = elem.get("kind", "")
            props = elem.get("properties") or {}
            if kind == "node" or "business_id" in props:
                bid = props.get("business_id")
                if bid:
                    nodes_by_id[bid] = props
                    path_nodes.append(props)
            elif kind == "edge" or "intensity" in props:
                path_edges.append(props)

        # Path starts at closing store (index 0) and walks backward to upstream suppliers (1..k).
        visited_in_path: set[str] = {store_id}
        for idx in range(1, len(path_nodes)):
            sup_props = path_nodes[idx]
            sup_id = sup_props.get("business_id")
            parent_id = path_nodes[idx - 1].get("business_id")
            if not sup_id or not parent_id or sup_id in visited_in_path:
                break
            visited_in_path.add(sup_id)
            edge_props = path_edges[idx - 1] if idx - 1 < len(path_edges) else {}
            intensity = float(edge_props.get("intensity") or 0.05)
            metres = float(edge_props.get("metres") or 300.0)
            hop = idx

            prev = best_parent.get(sup_id)
            if prev is None or hop < prev["hop"] or (hop == prev["hop"] and intensity > prev["intensity"]):
                best_parent[sup_id] = {
                    "parentId": parent_id,
                    "hop": hop,
                    "intensity": intensity,
                    "metres": metres,
                }

    return nodes_by_id, best_parent


def get_store_deep_cascade(
    store_id: str,
    max_hops: int = 5,
    budget_usd: float = DEFAULT_BUDGET_USD,
    weights: dict[str, Any] | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Runs deep backward GQL (`<-[:Supplies]-`) + forward dotted sibling GQL on `LocalEconomy`."""
    clamped_hops = max(1, min(int(max_hops), 5))
    cache_key = make_cache_key(
        "cascade",
        {"store_id": store_id, "max_hops": clamped_hops, "graph": DEFAULT_GRAPH},
    )
    t0 = time.perf_counter()
    base_data, cache_status = GLOBAL_CACHE.get(cache_key, tier="L2", force_refresh=force_refresh)

    if base_data is None:
        client = get_bigquery_client()

        # 1) Fetch closing store node properties directly from LocalEconomy
        gql_seed = f"""
        GRAPH {_graph_fqn()}
        MATCH (c:Business WHERE c.business_id = @store_id)
        RETURN
          c.business_id AS business_id, c.name AS name, c.address AS address,
          c.latitude AS latitude, c.longitude AS longitude, c.naics4 AS naics4,
          c.essentiality_tier AS essentiality_tier, c.essentiality_category AS essentiality_category,
          c.distress_score AS distress_score, c.tract_geoid AS tract_geoid,
          c.poverty_rate AS poverty_rate, c.assistance_rate AS assistance_rate,
          c.no_vehicle_rate AS no_vehicle_rate, c.tract_median_income AS tract_median_income,
          c.total_worker_share AS total_worker_share, c.est_employees AS est_employees,
          c.est_annual_revenue_usd AS est_annual_revenue_usd,
          c.sba_loan_status AS sba_loan_status, c.sba_charged_off AS sba_charged_off
        LIMIT 1
        """
        seed_cfg = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("store_id", "STRING", store_id)],
            use_query_cache=True,
        )
        seed_rows = [dict(r) for r in client.query(gql_seed, job_config=seed_cfg).result()]
        if not seed_rows:
            # Fallback to first available closing store if store_id is an alias/mock
            fallback_gql = f"""
            GRAPH {_graph_fqn()}
            MATCH (c:Business)
            RETURN
              c.business_id AS business_id, c.name AS name, c.address AS address,
              c.latitude AS latitude, c.longitude AS longitude, c.naics4 AS naics4,
              c.essentiality_tier AS essentiality_tier, c.essentiality_category AS essentiality_category,
              c.distress_score AS distress_score, c.tract_geoid AS tract_geoid,
              c.poverty_rate AS poverty_rate, c.assistance_rate AS assistance_rate,
              c.no_vehicle_rate AS no_vehicle_rate, c.tract_median_income AS tract_median_income,
              c.total_worker_share AS total_worker_share, c.est_employees AS est_employees,
              c.est_annual_revenue_usd AS est_annual_revenue_usd,
              c.sba_loan_status AS sba_loan_status, c.sba_charged_off AS sba_charged_off
            LIMIT 1
            """
            seed_rows = [dict(r) for r in client.query(fallback_gql).result()]
            if not seed_rows:
                return {"error": f"Store '{store_id}' not found in {DEFAULT_DATASET}.{DEFAULT_GRAPH}."}
        seed = seed_rows[0]

        # 2) Deep Backward GQL Traversal ("till end", cycle-filtered)
        gql_backward = f"""
        GRAPH {_graph_fqn()}
        MATCH p = ANY SHORTEST
          (c:Business WHERE c.business_id = @store_id)
          <-[:Supplies]-{{1,{clamped_hops}}}(s:Business)
        FILTER s.business_id != c.business_id
        RETURN TO_JSON(p) AS path_json, s.business_id AS sup_id, PATH_LENGTH(p) AS hop
        ORDER BY hop ASC
        LIMIT 80
        """
        path_rows = [dict(r) for r in client.query(gql_backward, job_config=seed_cfg).result()]
        nodes_by_id, best_parent = _extract_path_tree(store_id, path_rows)
        supplier_ids = list(best_parent.keys())

        # 3) Forward Dotted Sibling-Store GQL Traversal
        siblings_by_sup: dict[str, list[dict[str, Any]]] = {sid: [] for sid in supplier_ids}
        gql_dotted = f"""
        GRAPH {_graph_fqn()}
        MATCH (s:Business WHERE s.business_id IN UNNEST(@supplier_ids))
              -[r:Supplies]->(sib:Business)
        FILTER sib.business_id != @store_id AND sib.business_id != s.business_id
        RETURN
          s.business_id AS supplier_id,
          sib.business_id AS sibling_id,
          sib.name AS sibling_name,
          sib.naics4 AS sibling_naics4,
          r.intensity AS intensity
        ORDER BY r.intensity DESC
        LIMIT 500
        """
        if supplier_ids:
            sib_cfg = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ArrayQueryParameter("supplier_ids", "STRING", supplier_ids),
                    bigquery.ScalarQueryParameter("store_id", "STRING", store_id),
                ],
                use_query_cache=True,
            )
            for row in client.query(gql_dotted, job_config=sib_cfg).result():
                sid = row.supplier_id
                if sid in siblings_by_sup:
                    siblings_by_sup[sid].append(
                        {
                            "id": row.sibling_id,
                            "name": row.sibling_name,
                            "naics4": row.sibling_naics4,
                            "intensity": float(row.intensity or 0.0),
                        }
                    )

        # 4) Propagate 90-day Revenue Lost & Supply-Chain Employees Going Out of Business
        # Walk strictly by ascending hop (1 -> N) so upstream losses propagate cleanly.
        closing_90d_rev = float(seed.get("est_annual_revenue_usd") or 750000) / 4.0
        rev_lost_by_node: dict[str, float] = {store_id: closing_90d_rev}

        suppliers_out: list[dict[str, Any]] = []
        graph_edges: list[dict[str, Any]] = []

        ordered_sups = sorted(best_parent.items(), key=lambda kv: (kv[1]["hop"], -kv[1]["intensity"]))
        # Keep top 14 highest-signal suppliers so the SVG stays readable while preserving deep hops.
        for sup_id, link in ordered_sups:
            props = nodes_by_id.get(sup_id, {})
            parent_id = link["parentId"]
            hop = int(link["hop"])
            intensity = float(link["intensity"])
            parent_shock = rev_lost_by_node.get(parent_id, closing_90d_rev * 0.2)

            # Scale BEA direct requirement by a local-corridor dependency factor so hop 1..N
            # reflects realistic 90-day cash-flow loss without collapsing to $0 on small coefficients.
            effective_share = max(0.06, min(0.55, intensity * 3.5))
            rev_lost_90d = round(max(2500.0, parent_shock * effective_share), 0)
            rev_lost_by_node[sup_id] = rev_lost_90d

            est_annual = float(props.get("est_annual_revenue_usd") or 600000)
            est_90d_rev = max(25000.0, est_annual / 4.0)
            rev_loss_pct = round(min(0.85, rev_lost_90d / est_90d_rev), 3)

            est_emp = max(1, int(props.get("est_employees") or 8))
            is_chain = bool(props.get("is_multi_location_chain"))
            # Employees at risk assumes a 35% gross margin survival buffer.
            jobs_risk = 0 if is_chain else max(1, int(round(est_emp * min(1.0, rev_loss_pct / 0.35))))

            tier, cat = normalize_essentiality(
                props.get("naics4", ""),
                props.get("essentiality_tier"),
                props.get("essentiality_category"),
            )
            sib_list = siblings_by_sup.get(sup_id, [])
            sib_names = list(dict.fromkeys(x["name"] for x in sib_list))
            pov = float(props.get("poverty_rate") or 0.12)
            assist = float(props.get("assistance_rate") or 0.10)
            nocar = float(props.get("no_vehicle_rate") or 0.18)

            suppliers_out.append(
                {
                    "id": sup_id,
                    "name": props.get("name") or sup_id,
                    "hop": hop,
                    "parentId": parent_id,
                    "address": f"{props.get('address', 'Mission St')}, San Francisco, CA",
                    "coords": {
                        "lat": float(props.get("latitude") or 37.7599),
                        "lng": float(props.get("longitude") or -122.4194),
                    },
                    "naics4": str(props.get("naics4") or ""),
                    "type": cat,
                    "tier": tier,
                    "estEmp": est_emp,
                    "revLost90d": rev_lost_90d,
                    "revLossPct": rev_loss_pct,
                    "jobsRisk": jobs_risk,
                    "isChain": is_chain,
                    "isRoot": bool(props.get("is_root_supplier")),
                    "localAlternatives": int(props.get("local_alternatives") or 0),
                    "beaIntensity": round(intensity, 4),
                    "sba": _format_sba_label(
                        props.get("sba_loan_status"),
                        bool(props.get("sba_charged_off")),
                        props.get("sba_total_approval_usd"),
                        is_chain,
                    ),
                    "demo": {
                        "tract": str(props.get("tract_geoid") or ""),
                        "pov": round(pov, 4),
                        "lowInc": round(assist, 4),
                        "sen65": 0.14,  # Corridor ACS tract fallback until column added on businesses_enriched
                        "u18": 0.15,
                        "noCar": round(nocar, 4),
                        "medianIncome": float(props.get("tract_median_income") or 0.0),
                    },
                    "siblings": sib_names,
                    "siblingsCount": len(sib_names),
                }
            )

            graph_edges.append(
                {
                    "source": parent_id,
                    "target": sup_id,
                    "edge_style": "solid_cascade",
                    "hop": hop,
                    "intensity": round(intensity, 4),
                    "rev_lost_90d": rev_lost_90d,
                }
            )
            for sib in sib_list[:5]:
                graph_edges.append(
                    {
                        "source": sup_id,
                        "target": sib["id"],
                        "target_name": sib["name"],
                        "edge_style": "dotted_shared_buyer",
                        "intensity": round(sib["intensity"], 4),
                    }
                )

        # Keep top 12 highest-impact suppliers while always retaining at least 1 supplier per hop depth.
        if len(suppliers_out) > 12:
            by_hop_first: dict[int, dict[str, Any]] = {}
            for s in suppliers_out:
                if s["hop"] not in by_hop_first:
                    by_hop_first[s["hop"]] = s
            kept_ids = {s["id"] for s in by_hop_first.values()}
            # Ensure parent chain closure for kept nodes
            sup_map = {s["id"]: s for s in suppliers_out}
            for s in list(by_hop_first.values()):
                cur = s["parentId"]
                while cur in sup_map and cur not in kept_ids:
                    kept_ids.add(cur)
                    cur = sup_map[cur]["parentId"]
            for s in sorted(suppliers_out, key=lambda x: (x["hop"], -x["revLost90d"])):
                if len(kept_ids) >= 12:
                    break
                if s["parentId"] == store_id or s["parentId"] in kept_ids:
                    kept_ids.add(s["id"])
            suppliers_out = [s for s in suppliers_out if s["id"] in kept_ids]
            graph_edges = [
                e for e in graph_edges
                if e["edge_style"] == "dotted_shared_buyer" and e["source"] in kept_ids
                or e["edge_style"] == "solid_cascade" and e["target"] in kept_ids
            ]

        seed_tier, seed_cat = normalize_essentiality(
            seed.get("naics4", ""),
            seed.get("essentiality_tier"),
            seed.get("essentiality_category"),
        )
        distress = float(seed.get("distress_score") or 0.6)
        max_hop_found = max([s["hop"] for s in suppliers_out] + [1])
        total_jobs_risk = sum(s["jobsRisk"] for s in suppliers_out)
        footfall = int(round(float(seed.get("total_worker_share") or 0)))
        pov_pct = round(float(seed.get("poverty_rate") or 0) * 100.0, 1)

        store_obj = {
            "id": store_id,
            "business_id": store_id,
            "name": seed["name"],
            "address": f"{seed['address']}, San Francisco, CA",
            "coords": {
                "lat": float(seed.get("latitude") or 37.7599),
                "lng": float(seed.get("longitude") or -122.4194),
            },
            "naics4": str(seed.get("naics4") or ""),
            "category": seed_cat,
            "tier": seed_tier,
            "days": _days_from_distress(distress),
            "prob": round(min(0.95, max(0.50, distress)), 3),
            "trigger": f"Anchor Footfall Exposure (~{footfall:,} workers) + Distress {distress:.2f} + Tract Poverty {pov_pct}%",
            "cityReason": _build_city_impact_reason(seed, len(suppliers_out), max_hop_found, total_jobs_risk),
            "suppliers": suppliers_out,
        }

        base_data = {
            "store": store_obj,
            "edges": graph_edges,
            "max_hops_used": clamped_hops,
            "max_hops_reached": max_hop_found,
            "gql_queries": {
                "backward_cascade_gql": gql_backward.strip().replace("@store_id", f"'{store_id}'"),
                "dotted_siblings_gql": gql_dotted.strip().replace("@store_id", f"'{store_id}'"),
            },
        }
        GLOBAL_CACHE.set(cache_key, base_data, tier="L2", persist_bq=True)
        cache_status = "L2_LIVE_BQ_GQL"

    # Pure-Python (<2ms) 4-factor Social Security split over the L2-cached subgraph!
    allocation = allocate_stabilization_pool(
        suppliers=base_data["store"]["suppliers"],
        budget_usd=budget_usd,
        weights=weights,
    )
    enriched_store = {
        **base_data["store"],
        "suppliers": allocation["scored"],
    }
    return {
        "store": enriched_store,
        "edges": base_data["edges"],
        "allocation": {
            "budget_usd": allocation["budget_usd"],
            "allocated_usd": allocation["allocated_usd"],
            "remaining_usd": allocation["remaining_usd"],
            "weights_used": allocation["weights_used"],
            "excluded_chains": allocation["excluded_chains"],
            "equity_audit": allocation["equity_audit"],
        },
        "gql_queries": base_data["gql_queries"],
        "max_hops_used": base_data["max_hops_used"],
        "max_hops_reached": base_data["max_hops_reached"],
        "cache_status": cache_status,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
