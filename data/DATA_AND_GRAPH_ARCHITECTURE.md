# Community Economic Resilience — Data & Property Graph Architecture (`a4i_econ`)

This document explains how the 6 source tables in BigQuery combine into the unified node table **`a4i_econ.businesses_enriched`** and the BigQuery Property Graph **`a4i_econ.LocalEconomy`**, including exact feature definitions, REAL vs. MODELED provenance, edge directions, and query patterns for ADK agents.

---

## 1. End-to-End Architecture

```mermaid
flowchart LR
    subgraph Raw["6 Source Tables in BigQuery (a4i_econ)"]
        B["businesses (REAL)<br/>SF Registry storefronts"]
        TD["tract_demographics (REAL)<br/>ACS 2020 5-yr (No Race)"]
        SBA["borrowed_from (REAL)<br/>SBA 7(a) loans & charge-offs"]
        EB["employer_blocks (REAL jobs)<br/>LEHD/LODES workplace blocks"]
        SUP["supplies (MODELED pairing)<br/>BEA direct requirements"]
        FF["draws_footfall_from (MODELED)<br/>LEHD worker_share <= 500m"]
    end

    BE["a4i_econ.businesses_enriched<br/>(1 unified row per business_id)<br/>All features + distress_score"]

    subgraph PG["Property Graph: a4i_econ.LocalEconomy (Metadata Layer)"]
        N1(("Node: Business<br/>KEY: business_id"))
        N2(("Node: Employer<br/>KEY: block_id"))
        N1 -- "[:Supplies]<br/>supplier_id -> buyer_id" --> N1
        N2 -- "[:DrawsFootfall]<br/>block_id -> business_id" --> N1
    end

    B & TD & SBA & SUP & FF --> BE
    BE -. "NODE TABLE" .-> N1
    EB -. "NODE TABLE" .-> N2
    SUP -. "EDGE TABLE" .-> N1
    FF -. "EDGE TABLE" .-> N2
```

### SQL Files in This Repository
Run in order in BigQuery Studio (after the base 6 tables are loaded):
1. [`sql/01_create_businesses_enriched.sql`](sql/01_create_businesses_enriched.sql) — Creates `a4i_econ.businesses_enriched`.
2. [`sql/02_create_local_economy_graph.sql`](sql/02_create_local_economy_graph.sql) — Declares `CREATE OR REPLACE PROPERTY GRAPH a4i_econ.LocalEconomy`.
3. [`sql/03_validation_and_gql_queries.sql`](sql/03_validation_and_gql_queries.sql) — Key-uniqueness validation and the 6 core GQL/SQL queries.

> **Why one unified `businesses_enriched` table instead of a JSON table or separate feature table?**
> BigQuery Property Graph requires typed relational columns on a single `NODE TABLE` per label. Keeping all business features inside `businesses_enriched` lets GQL filter directly inside `MATCH` (e.g., `WHERE c.distress_score >= 0.70`) with zero extra joins and zero drift between SQL and GQL.

---

## 2. Source Tables (How Nodes & Edges Were Built)

| Table | Role | Key | Provenance | How It Was Built |
|---|---|---|---|---|
| `a4i_econ.businesses` | Base Node | `business_id` (`ttxid`) | **REAL** | SF Registered Business Locations (`location_end_date IS NULL`), filtered to corporate suffixes, non-residential addresses, and storefront NAICS families. |
| `a4i_econ.employer_blocks` | Node (`Employer`) | `block_id` (`w_geocode`) | **REAL jobs** / approx. coords | CA LEHD/LODES8 workplace blocks (`C000 > 0`) inside overlapping census tracts, placed at tract internal centroid. |
| `a4i_econ.supplies` | Edge (`Supplies`) | `edge_id` (`supplier_id\|buyer_id`) | **REAL industry rate / MODELED pairing** | Federal BEA direct requirements (`coefficient >= 0.005`), ubiquitous suppliers dropped (top 10%), paired within 1,200m, top 5 suppliers per buyer. |
| `a4i_econ.draws_footfall_from` | Edge (`DrawsFootfall`) | `edge_id` (`block_id\|business_id`) | **REAL job counts / MODELED pairing** | Employer block `jobs` split evenly across nearby consumer-facing businesses (NAICS `44, 45, 71, 72, 81`) within 500m (`worker_share`). |
| `a4i_econ.borrowed_from` | Folded into `businesses_enriched` | `business_id` | **FULLY REAL** | CA SBA 7(a) FOIA loans (non-individuals, SF ZIP prefix `941`) matched on normalized business name, carrying `loan_status` and `charged_off`. |
| `a4i_econ.tract_demographics` | Folded into `businesses_enriched` | `geo_id` (11-char FIPS) | **REAL** | ACS 2020 5-yr tract estimates (`poverty_rate`, `no_vehicle_rate`, `assistance_rate`, `median_income`, `total_pop`). Zero race/ethnicity columns. |

---

## 3. Data Dictionary: `a4i_econ.businesses_enriched`

One row per registered storefront (`KEY: business_id`).

| Column Group | Columns | Provenance | Description |
|---|---|---|---|
| **Identity & Location** | `business_id`, `name`, `legal_name`, `address`, `zip`, `naics`, `naics4`, `corridor`, `latitude`, `longitude` | **REAL** | Primary node key (`ttxid`), trade/legal names, industry code, and coordinates. *(Note: `zip` is mailing ZIP; use `latitude`/`longitude` for geography.)* |
| **Neighborhood Context** | `tract_geoid`, `tract_total_pop`, `tract_median_income`, `poverty_rate`, `assistance_rate`, `no_vehicle_rate` | **REAL** | Joined from `tract_demographics` via nearest census tract centroid in `employer_blocks`. **Zero race/ethnicity columns.** |
| **SBA Loan History** | `sba_loan_status`, `sba_charged_off`, `sba_total_approval_usd` | **REAL** | Aggregated from `borrowed_from`. Defaults to `'NONE'` / `FALSE` / `0.0` for businesses with no SBA 7(a) match. |
| **Network & Market Features** | `is_multi_location_chain`, `num_suppliers`, `max_supplier_intensity`, `other_stores_supplied_count`, `total_downstream_intensity`, `is_root_supplier`, `node_role`, `total_worker_share`, `top_block_worker_share`, `local_competitors`, `local_alternatives` | **MODELED / DERIVED** | Upstream supplier count & concentration (`supplies`), downstream reach (`supplies`), daytime footfall exposure (`draws_footfall_from`), same-`naics4` density within 500m, and corridor chain detection (`COUNT(*) > 1` on `legal_name`). |
| **Essentiality & Scale Proxies** | `essentiality_tier`, `essentiality_weight`, `essentiality_category`, `est_employees`, `est_annual_revenue_usd`, `financials_provenance` | **RULE-BASED & MODELED PROXY** | `MUST_HAVE` (`1.75x`: food/grocery/medical), `CORE_CORRIDOR` (`1.0x`), `NICE_TO_HAVE` (`0.5x`: discretionary retail/arts/personal). `est_employees` and `est_annual_revenue_usd` are NAICS proxies (`'MODELED_NAICS_PROXY'`). |
| **Distress Signal & Explainability** | `distress_score` (`0.0` to `1.0`), `contrib_poverty`, `contrib_supplier_conc`, `contrib_footfall_conc`, `contrib_competition`, `contrib_no_vehicle`, `distress_explanation` | **MODELED INDEX** | Relative closure-vulnerability index plus the exact point contribution of each of the 5 weighted features (summing directly to `distress_score`) and a 1-line human-readable `distress_explanation` string (see Section 4). |

---

## 4. Definition of `distress_score` (`0.0` to `1.0`)

Because public open data does not include private business financials (P&L, cash reserves, or lease expiration dates), `distress_score` is defined as a **relative closure-vulnerability index** normalized across the corridor via `PERCENT_RANK()` (NOT a calibrated actuarial bankruptcy probability):

| Feature | Weight | Source | Why It Signals Closure Risk |
|---|---|---|---|
| `poverty_rate` | **30%** | `tract_demographics` | Lower local consumer spending cushion and slower storefront recovery. |
| `max_supplier_intensity` | **20%** | `supplies` (incoming) | Heavy reliance on a single local supplier increases shock vulnerability. |
| `top_block_worker_share` | **20%** | `draws_footfall_from` (incoming) | High exposure to a single anchor employer block leaving. |
| `local_competitors` | **15%** | `businesses` (≤ 500m) | Same-`naics4` crowding compresses margins. |
| `no_vehicle_rate` | **15%** | `tract_demographics` | Captive walk-dependent trade and higher community impact on closure. |

- **Hard Override:** If `sba_charged_off = TRUE`, `distress_score = 1.0`.
- **Vulnerability vs. Cascade Impact:** `distress_score` only uses **incoming** dependencies (who *this* business relies on). **Outgoing** edges (`other_stores_supplied_count`, multi-hop reach) measure **cascade impact**, keeping fragility and systemic importance strictly separate.

---

## 5. Property Graph Schema (`a4i_econ.LocalEconomy`)

`a4i_econ.LocalEconomy` is a zero-copy metadata layer over 4 tables:

| Element | Table | Key | Direction | Exposed Properties |
|---|---|---|---|---|
| **Node: `Business`** | `a4i_econ.businesses_enriched` | `business_id` | — | `ALL COLUMNS` |
| **Node: `Employer`** | `a4i_econ.employer_blocks` | `block_id` | — | `block_id`, `tract`, `jobs` (`INT64`) |
| **Edge: `Supplies`** | `a4i_econ.supplies` | `edge_id` | `(supplier:Business) -[:Supplies]-> (buyer:Business)` | `intensity`, `metres` |
| **Edge: `DrawsFootfall`** | `a4i_econ.draws_footfall_from` | `edge_id` | `(emp:Employer) -[:DrawsFootfall]-> (b:Business)` | `worker_share` (`FLOAT64`), `metres` |

### Edge Direction & Bidirectional Traversal
Both suppliers and buyers are `Business` nodes connected by `supplier → buyer`. In GQL, you traverse **either direction** without changing the graph:
- **Forward `-[:Supplies]->` (Downstream):** If a *supplier* closes, which *buyers* lose supply? Also used to find **dotted sibling stores** supplied by the same supplier.
- **Backward `<-[:Supplies]-` (Upstream):** If a *main storefront* closes, which *upstream suppliers* (Tier-1 → Root) lose demand?

---

## 6. How the 6 Core Decision Questions Map to Queries

| Question | Query / Method (see `sql/03_validation_and_gql_queries.sql`) |
|---|---|
| **"If I fund nobody, which of these eleven closures does the most damage?"** | Query 1: `GRAPH_TABLE` + `ANY SHORTEST` 2-hop downstream & upstream traversal weighted by `est_employees`, `essentiality_weight`, and tract need. |
| **"Show me why this one and not that one."** | Query 2: Exact 1–2 hop paths comparing `link_strength` (`intensity`), `distance_m`, and exposed businesses. |
| **"Are any downstream businesses already fragile?"** | Query 3: Traversal returning `affected.distress_score`, `sba_loan_status`, `sba_charged_off`, and `poverty_rate`. |
| **"Nobody at the far end applied. Should they have?"** | Query 4: `FILTER NOT affected.business_id IN (...)` to surface high-distress, high-essentiality non-applicants. |
| **"What does \$8,000 actually change?"** | **Explicit Assumption (Not in Data):** State plainly that public data does not measure grant efficacy; declare the survival-probability uplift assumption (e.g., covering 90-day working-capital shortfall raises survival probability by Δp). |
| **"Whose neighborhood does this help?"** | Query 5: Compare funded grantees' tract `poverty_rate`, `no_vehicle_rate`, `assistance_rate`, and `naics4` industry mix against the corridor average (checking for BEA supply-density bias). |

---

## 7. BigQuery GQL & Responsible-AI Guardrails (For ADK Agents)

- **BigQuery GQL syntax:** Always start with `GRAPH a4i_econ.LocalEconomy`. Use `NEXT` + `FILTER` instead of `HAVING`. Use `ANY SHORTEST` and `{1,2}`–`{1,5}` with `LIMIT` to stay under the 2 MB visualization cap. Never use Spanner-only functions (`IS_ACYCLIC`, `IS_TRAIL`, `PROPERTY_EXISTS`).
- **Visualization:** Return paths wrapped in `RETURN TO_JSON(p) AS paths`.
- **Honest disclosures:** Always distinguish **REAL** sources (SF registry, SBA loans/charge-offs, LEHD jobs, ACS tracts) from **MODELED** signals (BEA pairings, LEHD footfall allocation, NAICS job/revenue proxies, `distress_score`), and disclose BEA structural bias toward input-heavy industries.
