# Agent Data Dictionary — `a4i_econ.businesses_enriched` & `a4i_econ.LocalEconomy`

Use this document as the authoritative schema and semantic reference for ADK agents querying BigQuery (`a4i_econ`) via BigQuery Built-in MCP (`execute_sql_readonly`).

---

## 1. Table: `a4i_econ.businesses_enriched` (Also Node Label `Business`)

**Grain:** 1 row per registered commercial-corridor storefront business (`KEY: business_id`).  
**Property Graph Exposure:** Exposed via `PROPERTIES ALL COLUMNS` on node label `Business` in `a4i_econ.LocalEconomy`.

### A. Identity & Location (REAL — San Francisco Open Data)
| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `business_id` | `STRING` | REAL | Unique Location ID (`ttxid`). Primary key for joins and graph traversals. |
| `name` | `STRING` | REAL | Trade / DBA name (`dba_name`) displayed to users. |
| `legal_name` | `STRING` | REAL | Registered corporate/ownership entity name (`ownership_name`). |
| `address` | `STRING` | REAL | Storefront street address (`full_business_address`). |
| `zip` | `STRING` | REAL | 5-digit **mailing** ZIP code (`business_zip`). Do NOT assume this is always the storefront ZIP—use `latitude`/`longitude` or `tract_geoid` for location. |
| `naics` | `STRING` | REAL | Full self-reported NAICS code (2–6 digits). |
| `naics4` | `STRING` | REAL | 4-digit NAICS industry code used for industry grouping, competition, and essentiality. |
| `corridor` | `STRING` | REAL | San Francisco commercial corridor name (e.g., `'Mission Street'`, `'Central Market'`). |
| `latitude` | `FLOAT64` | REAL | Storefront latitude (WGS84). |
| `longitude` | `FLOAT64` | REAL | Storefront longitude (WGS84). |

### B. Neighborhood Demographics (REAL — Census ACS 2020 5-Year, Zero Race Columns)
*Joined to each business via its nearest census tract centroid in `employer_blocks`.*

| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `tract_geoid` | `STRING` | REAL | 11-character Census tract FIPS code (leading zero preserved, e.g., `'06075020900'`). |
| `tract_total_pop` | `FLOAT64` | REAL | Total **residential** population living in the tract (separate from daytime workers). |
| `tract_median_income` | `FLOAT64` | REAL | Median household income in USD for the tract. |
| `poverty_rate` | `FLOAT64` | REAL | Share (`0.0–1.0`) of tract residents below the federal poverty line. |
| `assistance_rate` | `FLOAT64` | REAL | Share (`0.0–1.0`) of tract households receiving public assistance or SNAP. |
| `no_vehicle_rate` | `FLOAT64` | REAL | Share (`0.0–1.0`) of tract households with no vehicle (higher = more walk-dependent local demand). |

### C. SBA Loan Outcomes (REAL — SBA 7(a) FOIA FY2020–Present)
*Aggregated per `business_id` from `a4i_econ.borrowed_from`. Most corridor businesses have never taken an SBA loan; `'NONE'` means no SBA match, NOT missing data.*

| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `sba_loan_status` | `STRING` | REAL | SBA loan status (`'EXEMPT'`, `'P I F'`, `'CANCLD'`, `'COMMIT'`, `'CHGOFF'`, or `'NONE'` if no SBA loan matched). |
| `sba_charged_off` | `BOOL` | REAL | `TRUE` if any matched SBA 7(a) loan was charged off (real historical business failure); `FALSE` otherwise. |
| `sba_total_approval_usd` | `FLOAT64` | REAL | Total gross SBA 7(a) loan dollars approved for this business (`0.0` if none). |

### D. Network & Market Structure (MODELED / DERIVED)
| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `is_multi_location_chain` | `BOOL` | DERIVED | `TRUE` if the same normalized `legal_name` appears >1 time on the corridor. Exclude chains from micro-grants. |
| `num_suppliers` | `INT64` | MODELED (BEA) | Count of incoming `Supplies` edges (`buyer_id = business_id`, max 5). |
| `max_supplier_intensity` | `FLOAT64` | MODELED (BEA) | Highest BEA direct requirement coefficient (`MAX(intensity)`) from any single local supplier (`0.0` if none). Measures upstream single-supplier reliance. |
| `other_stores_supplied_count` | `INT64` | MODELED (BEA) | Count of distinct downstream buyers (`COUNT(DISTINCT buyer_id)`) this business supplies (`0` for leaves). |
| `total_downstream_intensity` | `FLOAT64` | MODELED (BEA) | Sum of BEA `intensity` across all outgoing `Supplies` edges from this business (`0.0` for leaves). |
| `is_root_supplier` | `BOOL` | MODELED (BEA) | `TRUE` if `num_suppliers = 0` AND `other_stores_supplied_count > 0` (start of a local supply chain). |
| `node_role` | `STRING` | MODELED (BEA) | `'upstream_supplier'` if `other_stores_supplied_count > 0`, else `'corridor_leaf'`. |
| `total_worker_share` | `FLOAT64` | MODELED (LEHD) | `SUM(worker_share)` from all `employer_blocks` within 500 m (`draws_footfall_from`). **NOT** this business's employees and **NOT** actual customer visits—it is a modeled daytime worker-pool proxy (`0.0` for non-consumer NAICS). |
| `top_block_worker_share` | `FLOAT64` | MODELED (LEHD) | `MAX(worker_share)` from the single largest employer block within 500 m. Measures vulnerability to one anchor employer block leaving (`0.0` for non-consumer NAICS). |
| `local_competitors` | `INT64` | DERIVED (SF) | Count of *other* businesses on the corridor with the exact same `naics4` within 500 m. |
| `local_alternatives` | `INT64` | DERIVED (SF) | Count of *other* businesses on the entire corridor with the same `naics4` (`0` = sole local provider of that industry on the corridor). |

### E. Essentiality & Scale Proxies (RULE-BASED / MODELED PROXY)
| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `essentiality_tier` | `STRING` | RULE-BASED | `'MUST_HAVE'` (food/grocery/medical/care), `'CORE_CORRIDOR'` (dining/repair/services), or `'NICE_TO_HAVE'` (discretionary retail/arts/personal). |
| `essentiality_weight` | `FLOAT64` | RULE-BASED | Numeric multiplier: `1.75` (`MUST_HAVE`), `1.00` (`CORE_CORRIDOR`), `0.50` (`NICE_TO_HAVE`). |
| `essentiality_category` | `STRING` | RULE-BASED | Human-readable sector bucket (e.g., `'Food Manufacturing & Groceries'`, `'Medical, Pharmacy & Care'`). |
| `est_employees` | `INT64` | MODELED PROXY | Estimated business headcount from NAICS sector averages (`15` mfg, `12` food/grocery, `9` health/prof, `6` other). **Never report as measured payroll headcount.** |
| `est_annual_revenue_usd` | `INT64` | MODELED PROXY | Estimated annual revenue in USD from NAICS benchmarks (`$550k–$1.2M`). **Never report as measured financials.** |
| `financials_provenance` | `STRING` | METADATA | Constant `'MODELED_NAICS_PROXY'` reminding downstream consumers/agents that `est_employees` and `est_annual_revenue_usd` are proxies. |

### F. Distress Signal & Explainability (MODELED INDEX)
*`distress_score` is a relative closure-vulnerability index in `[0.0, 1.0]` across the corridor (NOT a calibrated actuarial bankruptcy probability).*

| Field Name | Type | Provenance | Meaning & Agent Notes |
|---|---|---|---|
| `contrib_poverty` | `FLOAT64` | MODELED | Weighted point contribution (`0.30 × PERCENT_RANK(poverty_rate)`), range `0.000–0.300`. |
| `contrib_supplier_conc` | `FLOAT64` | MODELED | Weighted point contribution (`0.20 × PERCENT_RANK(max_supplier_intensity)`), range `0.000–0.200`. |
| `contrib_footfall_conc` | `FLOAT64` | MODELED | Weighted point contribution (`0.20 × PERCENT_RANK(top_block_worker_share)`), range `0.000–0.200`. |
| `contrib_competition` | `FLOAT64` | MODELED | Weighted point contribution (`0.15 × PERCENT_RANK(local_competitors)`), range `0.000–0.150`. |
| `contrib_no_vehicle` | `FLOAT64` | MODELED | Weighted point contribution (`0.15 × PERCENT_RANK(no_vehicle_rate)`), range `0.000–0.150`. |
| `distress_score` | `FLOAT64` | MODELED | Sum of the 5 `contrib_*` fields (`0.000–1.000`), overridden to `1.0` if `sba_charged_off = TRUE`. |
| `distress_explanation` | `STRING` | MODELED | Human-readable breakdown of exact raw values and point contributions summing to `distress_score`. |

---

## 2. Property Graph: `a4i_econ.LocalEconomy`

### Nodes
1. **`Business`** (table: `a4i_econ.businesses_enriched`, `KEY: business_id`)
   - Exposes **all 43 columns** listed in Section 1 (`PROPERTIES ALL COLUMNS`).
2. **`Employer`** (table: `a4i_econ.employer_blocks`, `KEY: block_id`)
   - `block_id` (`STRING`): 15-character Census block code (`w_geocode`).
   - `tract` (`STRING`): 11-character parent Census tract FIPS.
   - `jobs` (`INT64`, **REAL**): Total LEHD workplace jobs in that census block (location approximated to tract internal point).

### Edges
1. **`Supplies`** (table: `a4i_econ.supplies`, `KEY: edge_id`)
   - **Direction:** `(supplier:Business) -[:Supplies]-> (buyer:Business)`
   - **Properties:**
     - `intensity` (`FLOAT64`, **REAL rate / MODELED pairing**): BEA direct requirement coefficient (cents of input per dollar of buyer's output, `>= 0.005`).
     - `metres` (`FLOAT64`, **REAL distance**): Haversine distance between the two storefronts (`<= 1,200 m`).
   - **How to traverse:**
     - **Forward `-[:Supplies]->{1,2}`:** Downstream buyers exposed if a *supplier* closes, OR other active *sibling stores* supplied by that supplier.
     - **Backward `<-[:Supplies]-{1,5}`:** Upstream Tier-1 → Root *suppliers* losing demand if a *buyer/main store* closes.
2. **`DrawsFootfall`** (table: `a4i_econ.draws_footfall_from`, `KEY: edge_id`)
   - **Direction:** `(emp:Employer) -[:DrawsFootfall]-> (b:Business)`
   - **Properties:**
     - `worker_share` (`FLOAT64`, **MODELED**): `emp.jobs` divided equally across all consumer-facing businesses within 500 m of `emp`. Daytime footfall exposure proxy—NOT actual customer counts and NOT the business's own employees.
     - `metres` (`FLOAT64`, **APPROXIMATE**): Haversine distance from the tract centroid to the storefront (`<= 500 m`).

---

## 3. Mandatory Guardrails for the Agent

1. **Never claim exact "jobs lost" or exact "revenue lost" as measured facts:** Always describe `est_employees` and `est_annual_revenue_usd` as **modeled NAICS proxies**, and describe `worker_share` as a **modeled daytime footfall exposure proxy** (never as actual customer counts or storefront employees).
2. **Never claim `distress_score` is a literal bankruptcy probability:** Call it a **relative closure-vulnerability index** and cite `distress_explanation` / `contrib_*` when explaining why a business scored high.
3. **Never fabricate grant efficacy ("What does \$8,000 change?"):** Public data does not measure how grants change closure probability—explicitly state the working-capital / survival-uplift assumption.
4. **Always disclose BEA structural bias & zero race inputs:** Input-heavy industries (food/manufacturing) accumulate more BEA `Supplies` edges than service businesses; race/ethnicity columns are excluded by design and reserved for post-hoc equity auditing.
5. **BigQuery GQL syntax rules:** Start queries with `GRAPH a4i_econ.LocalEconomy`; use `NEXT` + `FILTER` instead of `HAVING`; use `ANY SHORTEST` on multi-hop patterns to avoid double-counting; never use Spanner-only functions (`IS_ACYCLIC`, `IS_TRAIL`, `PROPERTY_EXISTS`); return `TO_JSON(p) AS paths` for graph visualizations.
