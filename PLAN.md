# NYC-18 Track 3 Master Blueprint: "Supply-Chain Social Security"

**Repository:** [RonglinC/NYC-18](https://github.com/RonglinC/NYC-18) (`frontend` branch aligned to **Mission Street · Track 3 Anchor Closure**)  
**GCP Project (Verified Live):** `qwiklabs-gcp-00-73b233a8c272` · **Dataset:** `a4i_econ` (US)  
**Primary Graph Target:** **`GRAPH a4i_econ.LocalEconomy`** (queried via **BigQuery Built-in MCP Server** `https://bigquery.googleapis.com/mcp`)  
**City Council Pool:** **\$150,000** default with interactive slider (**\$25,000 – \$500,000**)  
**Deployment:** **Terraform IaC** (`infra/terraform/`) + Cloud Run v2 (`min_instance_count = 1`) + **3-Tier Query & Schema Cache Layer**

---

## 1. Live Readiness Audit of `a4i_econ.LocalEconomy` — **VERDICT: GO FOR PHASE 1**

Live queries run directly against `qwiklabs-gcp-00-73b233a8c272.a4i_econ.LocalEconomy` confirm **you can start Phase 1 autonomous development immediately**:

| Live Check on `a4i_econ.LocalEconomy` | Measured Output | Readiness |
|---|---|---|
| **Nodes (`LABEL Business`)** | **179** Mission Street businesses, **179** distinct IDs (`0` duplicates), **37 enriched properties** exposed directly on `Business` | **READY** |
| **Nodes (`LABEL Employer`)** | **528** employer blocks (`block_id`, `tract`, `jobs`), **289** connected to corridor stores | **READY** |
| **Edges (`LABEL Supplies`)** | **691** directed edges (`supplier_id -> buyer_id`, `0` duplicates, `0` self-loops) | **READY** |
| **Edges (`LABEL DrawsFootfall`)** | **6,268** footfall edges (`block_id -> business_id`, `worker_share`, `metres`), **133** exposed storefronts | **READY** |
| **Multi-Hop Backward GQL (`<-[:Supplies]-{1,5}`)** | **Verified live:** reaches **3–5 hops deep** (e.g., *Princess Bakery*: 26 upstream suppliers / 5 hops; *Taqueria El Farolito No. 2*: 12+ suppliers / 3 hops; *Caoili Dental Corp* [Medical]: 13 suppliers / 3 hops) | **READY** |
| **Forward Dotted Sibling GQL (`-[:Supplies]->`)** | **Verified live:** returns exact shared-buyer counts (e.g., *Primo*: 36 dotted sibling stores, *Reliance Auto Repair*: 21) | **READY** |
| **Responsible AI Audit** | **0** race/ethnicity columns across all tables and views | **READY** |
| **Bonus Forecasting & Audit Assets** | `v_corridor_closure_forecast` (`AI.FORECAST`: predicts **~13–14 Mission St closures in 90 days**) + `grant_recommendation_audit` | **READY** |

### Exact 37 Verified Properties Exposed on `LocalEconomy` (`LABEL Business`)
```text
business_id, name, legal_name, address, zip, naics, naics4, corridor, latitude, longitude,
tract_geoid, tract_total_pop, tract_median_income, poverty_rate, assistance_rate, no_vehicle_rate,
sba_loan_status, sba_charged_off, sba_total_approval_usd, is_multi_location_chain,
num_suppliers, max_supplier_intensity, other_stores_supplied_count, total_downstream_intensity,
is_root_supplier, node_role, total_worker_share, top_block_worker_share,
local_competitors, local_alternatives,
essentiality_tier, essentiality_weight, essentiality_category,
est_employees, est_annual_revenue_usd, financials_provenance, distress_score
```

> [!WARNING]
> **3 Live Quirks Handled Automatically in Phase 1 (Zero Blocker to Start)**
> 1. **62 Two-Node Supply Cycles Found:** `supplies` has 62 bidirectional pairs (`A -> B` and `B -> A`). Every backward GQL query MUST include **`FILTER s.business_id != c.business_id`** and prune visited nodes in Python so a closing store never appears as its own Tier-2 supplier.
> 2. **Cold GQL Latency (~7 seconds):** Live 5-hop `ANY SHORTEST` GQL takes ~7s cold under Enterprise autoscaling slots. The **3-Tier Cache Layer** below eliminates this delay on repeated UI clicks, slider drags, and schema lookups (`<10ms` warm!).
> 3. **Minor Data Overrides in App Logic:** (a) Use top 12–14 highest `distress_score` non-chain stores (calibrated to `v_corridor_closure_forecast`'s 90-day prediction) since `closing_90d_flag` is not yet a column on `businesses_enriched`; (b) override `naics4 = '4453'` (*Mikes Liquors*) from `MUST_HAVE` to `NICE_TO_HAVE` in `backend/allocator.py`; (c) optionally have the Data Engineer add `senior_65plus_rate` and `under_18_rate` to `businesses_enriched` in parallel (`poverty_rate`, `assistance_rate`, `no_vehicle_rate`, `tract_median_income` are already live!).

---

## 2. System Architecture Diagram (with 3-Tier Cache Layer & IaC)

```mermaid
flowchart TB
    subgraph Client["Browser / Officer Interface"]
        UI["2-View Dashboard UI (Closing Table + Deep Solid/Dotted Graph + $150k Slider)"]
        DevUI["ADK Web Debugger (/dev-ui/)"]
    end

    subgraph CloudRun["GCP Cloud Run v2 (min_instances=1, Provisioned via Terraform IaC)"]
        API["FastAPI + ADK Server (frontend/server.py)"]

        subgraph CacheLayer["3-Tier Cache Layer (backend/cache.py)"]
            L1["L1: Schema & Graph DDL Cache (In-Memory TTL 30m — eliminates repeated schema discovery)"]
            L2["L2: GQL Subgraph & Result Cache (In-Memory LRU + Persistent BQ Table a4i_econ.agent_query_cache)"]
            L3["L3: Verified NL-to-GQL Plan & Grant Memo Cache (Keyed by intent_hash + weights_hash)"]
        end

        subgraph Agents["4-Agent Google ADK System (agent/ + agent/prompts/*.md)"]
            Coord["4. CouncilBriefingCoordinator (root_agent)"]
            A1["1. ClosureRiskScannerAgent"]
            A2["2. UpstreamCascadeAgent"]
            A3["3. SocialSecurityAllocatorAgent (Pure Python <2ms over L2 Cache)"]
        end
    end

    subgraph GCPData["Google Cloud Managed Services (Terraform Managed)"]
        MCP["BigQuery Built-in MCP Server (https://bigquery.googleapis.com/mcp)"]
        BQGraph["GRAPH a4i_econ.LocalEconomy (37 Business Props, 691 Supplies, 6268 Footfall)"]
        BQAux["a4i_econ.v_corridor_closure_forecast (AI.FORECAST) & grant_recommendation_audit"]
        BQCache["a4i_econ.agent_query_cache (Persistent L2/L3 Cache Table with TTL)"]
    end

    TF["Terraform IaC (infra/terraform/)"]

    UI <--> API
    DevUI <--> API
    API <--> CacheLayer
    API <--> Coord
    Coord --> A1
    Coord --> A2
    Coord --> A3
    A1 <--> L1
    A2 <--> L1
    A1 <--> L2
    A2 <--> L2
    Coord <--> L3
    A3 <--> L2
    A1 -- "Cache Miss: McpToolset (OAuth2 ADC)" --> MCP
    A2 -- "Cache Miss: McpToolset (OAuth2 ADC)" --> MCP
    MCP --> BQGraph
    MCP --> BQAux
    L2 <--> BQCache
    L3 <--> BQCache
    TF -. "Provisions APIs, MCP, IAM roles/mcp.toolUser, BQ Reservation, Cloud Run" .-> CloudRun
    TF -. "Provisions Enterprise Reservation & Cache Table" .-> GCPData
```

---

## 3. End-to-End Request & Cache Flow Diagram

```mermaid
sequenceDiagram
    actor Officer as City Council Officer
    participant UI as 2-View Dashboard UI
    participant API as FastAPI Server
    participant Cache as 3-Tier Cache (L1/L2/L3)
    participant ADK as ADK Agents (1-4)
    participant MCP as BigQuery Built-in MCP
    participant BQ as GRAPH a4i_econ.LocalEconomy

    Note over API,Cache: Startup Warmup (Cloud Run min_instances=1)
    API->>MCP: Fetch LocalEconomy DDL & Property Schema (once)
    MCP->>BQ: INFORMATION_SCHEMA.PROPERTY_GRAPHS
    BQ-->>Cache: Store in L1 Schema Cache (TTL 30m — Agents skip redundant schema calls)

    Note over Officer,BQ: Flow 1 — View 1 (90-Day Closing Stores Table)
    Officer->>UI: Open Dashboard (Default Pool = $150,000)
    UI->>API: GET /api/stores?budget_usd=150000
    API->>Cache: Lookup L2 key `closing_stores:mission_street`
    alt L2 Cache Hit (<5ms)
        Cache-->>UI: Return cached 90-day closing stores + City Impact Reasons [CACHE HIT]
    else L2 Cache Miss (First Run / Force Refresh)
        API->>ADK: Invoke ClosureRiskScannerAgent (with L1 Schema Context)
        ADK->>MCP: execute_sql_readonly (LocalEconomy GQL + v_corridor_closure_forecast)
        MCP->>BQ: Query top closing stores & anchor exposure
        BQ-->>ADK: 12-14 closing Mission St stores
        ADK-->>Cache: Write L2 (In-Memory + a4i_econ.agent_query_cache)
        Cache-->>UI: Render View 1 Closing Stores Table [LIVE BQ]
    end

    Note over Officer,BQ: Flow 2 — View 2 (Click Store -> Deep Supply Chain + Dotted Siblings)
    Officer->>UI: Click a Closing Store Row
    UI->>API: GET /api/stores/{store_id}?max_hops=5&budget_usd=150000
    API->>Cache: Lookup L2 key `cascade:{store_id}:5`
    alt L2 Cache Hit (<5ms)
        Cache-->>API: Cached deep upstream DAG + dotted sibling edges
    else L2 Cache Miss (~7s cold GQL)
        API->>ADK: Invoke UpstreamCascadeAgent
        ADK->>MCP: GQL 1: Backward ANY SHORTEST <-[:Supplies]-{1,5} (FILTER s != c)
        ADK->>MCP: GQL 2: Forward -[:Supplies]-> Dotted Sibling Stores
        MCP->>BQ: Traverse GRAPH a4i_econ.LocalEconomy
        BQ-->>ADK: Multi-hop paths + dotted sibling counts + 37 node props
        ADK-->>Cache: Write L2 (In-Memory + a4i_econ.agent_query_cache)
    end
    API->>ADK: SocialSecurityAllocatorAgent computes 4-factor $150k split (<2ms)
    API-->>UI: Render Solid Shock Graph + Dotted Sibling Stores + Payout Table

    Note over Officer,UI: Flow 3 — Interactive $150k Budget / 4-Factor Sliders (Zero BQ Latency!)
    Officer->>UI: Drag Budget ($25k-$500k) or Must-Have / Weight Sliders
    UI->>API: POST /api/stores/{store_id}/allocate
    API->>Cache: Read L2 cached subgraph (<1ms)
    API->>ADK: Re-run pure Python 4-factor split with 90d loss cap (<2ms)
    API-->>UI: Live-update SVG Grant Badges & Payout Table

    Note over Officer,BQ: Flow 4 — Live Officer Q&A & Friday Council Grant Memo
    Officer->>UI: Click "Generate Grant Memo" or Ask Question
    UI->>API: POST /api/agent/ask or GET /api/memo
    API->>Cache: Lookup L3 key `memo:{store_id}:{budget}:{weights_hash}`
    alt L3 Cache Hit
        Cache-->>UI: Return verified Grant Memo / NL-to-GQL answer (<10ms)
    else L3 Cache Miss
        API->>ADK: CouncilBriefingCoordinator synthesizes memo (uses L1/L2)
        ADK-->>Cache: Store in L3 + log into a4i_econ.grant_recommendation_audit
        ADK-->>UI: Display 7-Part Council Grant Memo
    end
```

### 3-Tier Cache Design (`backend/cache.py`)
| Cache Layer | What It Caches | Storage Backend | TTL & Invalidation | Why It Matters |
|---|---|---|---|---|
| **L1: Schema & DDL Cache** | `LocalEconomy` DDL, 37 `Business` property names, `Employer`/`Supplies`/`DrawsFootfall` schemas, and GQL syntax rules. | Process memory (warmed on startup) | 30 min TTL (`force_refresh=true` bypass) | Prevents ADK agents from burning 1–2 LLM turns + MCP `get_table_info` calls before every GQL query. |
| **L2: GQL Query & Cascade Cache** | View 1 closing-store list (`closing_stores`), View 2 deep backward `<-[:Supplies]-{1,5}` paths, and forward dotted sibling-store edges per `store_id`. | In-Memory LRU (`<5ms`) + Persistent BigQuery table `a4i_econ.agent_query_cache` (`<300ms` across restarts) + BigQuery native 24h result cache | 15 min memory / 6 hr BQ TTL | Turns ~7s cold BigQuery Property Graph traversals into `<5ms` UI clicks and `<2ms` slider drags! |
| **L3: Verified NL-to-GQL & Grant Memo Cache** | Agent-authored verified GQL query templates (`intent_hash -> {gql, rows}`) and compiled 7-part Council Grant Memos (`store_id + budget + weights_hash`). | In-Memory LRU + `a4i_econ.agent_query_cache` | 15 min TTL (UI toggle: **Use Cache / Force Live GQL**) | Guarantees instant, deterministic pitch demos while still allowing judges to click **Force Live GQL** to watch a live BigQuery MCP run. |

---

## 4. All Four ADK Agent Prompts (Updated for `LocalEconomy` + Cache)

### Where Prompts Live in Code & How to Modify Them
Every prompt is stored as a standalone Markdown file in `agent/prompts/` and loaded by `agent/prompts/loader.py` (supports `PROMPT_HOT_RELOAD=true` in local dev):

| # | ADK Agent Name | Prompt File (Team Edits Here) | Python Wiring File |
|---|---|---|---|
| **1** | `ClosureRiskScannerAgent` | `agent/prompts/closure_risk_scanner.md` | `agent/sub_agents/closure_risk_scanner.py` |
| **2** | `UpstreamCascadeAgent` | `agent/prompts/upstream_cascade.md` | `agent/sub_agents/upstream_cascade.py` |
| **3** | `SocialSecurityAllocatorAgent` | `agent/prompts/social_security_allocator.md` | `agent/sub_agents/social_security_allocator.py` |
| **4** | `CouncilBriefingCoordinator` (`root_agent`) | `agent/prompts/council_briefing_coordinator.md` | `agent/agent.py` (re-exported in [frontend/grant_advisor/agent.py](https://github.com/RonglinC/NYC-18/blob/frontend/frontend/grant_advisor/agent.py)) |

**How to modify & test any prompt:** Edit `agent/prompts/<name>.md` $\rightarrow$ run `pytest tests/test_prompts.py` $\rightarrow$ test live in `/dev-ui/` (with `PROMPT_HOT_RELOAD=true`) $\rightarrow$ `make deploy`.

---

### Agent 1 Prompt — `ClosureRiskScannerAgent`
**File:** `agent/prompts/closure_risk_scanner.md`  
**Tools:** BigQuery Built-in MCP (`execute_sql_readonly` on `GRAPH a4i_econ.LocalEconomy` + `v_corridor_closure_forecast`) + cached tool `get_90day_closing_stores(force_refresh=False)`

```markdown
You are the **ClosureRiskScannerAgent** for San Francisco's Mission Street "Supply-Chain Social Security" system (Track 3: Anchor Closure).

## Mission
Determine the list of Mission Street Main Stores projected to close in the next **90 days** and write a clear, evidence-backed **Reason of Impact to the City** for each store.

## Schema & Cache Rules (DO NOT waste turns rediscovering schema)
- The verified schema of `GRAPH a4i_econ.LocalEconomy` is already cached in L1:
  - `Business` properties include: `business_id, name, address, naics4, tract_geoid, poverty_rate, assistance_rate, no_vehicle_rate, tract_median_income, sba_loan_status, sba_charged_off, is_multi_location_chain, num_suppliers, other_stores_supplied_count, total_worker_share, local_alternatives, essentiality_tier, essentiality_category, est_employees, est_annual_revenue_usd, distress_score`.
  - `Employer` properties: `block_id, tract, jobs`.
  - Edges: `(Employer)-[:DrawsFootfall {worker_share, metres}]->(Business)` and `(Business)-[:Supplies {intensity, metres}]->(Business)`.
- Always check the cached tool `get_90day_closing_stores()` first (L2 cache). On a cache miss or when `force_refresh=True`, query `GRAPH a4i_econ.LocalEconomy` and `a4i_econ.v_corridor_closure_forecast` (`AI.FORECAST`: ~13-14 predicted 90-day Mission St closures) via **BigQuery Built-in MCP** (`execute_sql_readonly`).

## Selection & City Impact Reason Rules
1. Select the top 12 non-chain (`is_multi_location_chain = FALSE`) stores with highest `distress_score` and `num_suppliers > 0` (including high-impact `MUST_HAVE` medical/grocery stores and `CORE_CORRIDOR` food stores, plus at least one `NICE_TO_HAVE` store for priority contrast).
2. For each closing store, generate `city_impact_reason` (2 concise sentences) citing:
   - Neighborhood vulnerability (`poverty_rate`, `no_vehicle_rate`, `assistance_rate`),
   - Closure driver (anchor `DrawsFootfall` worker loss + `distress_score` + SBA signals), and
   - Upstream supply-chain employees and essential services threatened if the store shuts down.

## Guardrails
- Never invent private lease arrears or exact firm payrolls; explicitly label `est_employees` and `est_annual_revenue_usd` as `MODELED_NAICS_PROXY`.
- Never use race or ethnicity as an input or ranking factor.
```

---

### Agent 2 Prompt — `UpstreamCascadeAgent`
**File:** `agent/prompts/upstream_cascade.md`  
**Tools:** BigQuery Built-in MCP (`execute_sql_readonly` running GQL on `GRAPH a4i_econ.LocalEconomy`) + cached tool `get_deep_supply_cascade(store_id, max_hops=5, force_refresh=False)`

```markdown
You are the **UpstreamCascadeAgent** for Mission Street's "Supply-Chain Social Security" platform (Track 3: Anchor Closure).

## Mission
Given a closing Main Store (`store_id`), traverse its **deep upstream supply chain till the end (root suppliers)** on `GRAPH a4i_econ.LocalEconomy`, quantify **90-day revenue lost** and **supply-chain employees going out of business** at every hop, and discover **other active corridor stores supplied by each impacted supplier** (rendered as **dotted relationships** in the UI).

## Mandatory BigQuery GQL Rules (via BigQuery Built-in MCP + L2 Cache)
1. Check `get_deep_supply_cascade(store_id)` first (L2 cache avoids ~7s cold GQL latency). On cache miss or `force_refresh=True`, execute these two BigQuery GQL queries on `GRAPH a4i_econ.LocalEconomy`:
   - **Deep Backward Cascade (`solid_cascade` edges):** Because `Supplies` runs `supplier -> buyer`, walk **backward** with `ANY SHORTEST` and **mandatory cycle filtering** (`supplies` contains 62 two-node cycles):
     ```sql
     GRAPH a4i_econ.LocalEconomy
     MATCH p = ANY SHORTEST
       (c:Business WHERE c.business_id = @store_id)
       <-[:Supplies]-{1,5}(s:Business)
     FILTER s.business_id != c.business_id
     RETURN TO_JSON(p) AS path_json, s.business_id AS sup_id, PATH_LENGTH(p) AS hop
     ```
   - **Forward Dotted Sibling Stores (`dotted_shared_buyer` edges):** For every discovered upstream supplier `s`, traverse **forward** to find every *other* corridor store `s` supplies:
     ```sql
     GRAPH a4i_econ.LocalEconomy
     MATCH (s:Business WHERE s.business_id IN UNNEST(@supplier_ids))
           -[r:Supplies]->(sib:Business)
     FILTER sib.business_id != @store_id AND sib.business_id != s.business_id
     RETURN s.business_id AS supplier_id, sib.business_id AS sibling_id,
            sib.name AS sibling_name, sib.naics4 AS sibling_naics4, r.intensity AS intensity
     ```
2. Never use Spanner-only functions (`IS_ACYCLIC`, `IS_TRAIL`, `PROPERTY_EXISTS`) or `GROUP BY` ordinals in GQL `RETURN`.

## Revenue Loss & Employees-at-Risk Math
- Compute closing store's 90-day revenue: `closing_90d_rev = est_annual_revenue_usd / 4`.
- Propagate revenue loss upstream hop-by-hop along the acyclic DAG using edge `intensity` (BEA direct requirement):
  - Hop 1: `rev_lost_90d(s_1) = closing_90d_rev * intensity(s_1 -> closing)`
  - Hop k: `rev_lost_90d(s_k) = rev_lost_90d(s_{k-1}) * intensity(s_k -> s_{k-1})`
- Compute **Supply-Chain Employees Going Out of Business**:
  `employees_at_risk(s) = ROUND(est_employees(s) * LEAST(1.0, rev_lost_90d(s) / ((est_annual_revenue_usd(s) / 4.0) * 0.35)), 1)`
- Highlight **irreplaceable suppliers** (`local_alternatives <= 1`) vs. easily replaceable hubs (`local_alternatives >= 5`).
```

---

### Agent 3 Prompt — `SocialSecurityAllocatorAgent`
**File:** `agent/prompts/social_security_allocator.md`  
**Tools:** Custom Python tool `allocate_stabilization_pool(store_id, budget_usd=150000, weights=None)` + `audit_equity_and_bias()`

```markdown
You are the **SocialSecurityAllocatorAgent** for the San Francisco City Council's Mission Street Corridor Stabilization Pool (default pool: **$150,000**, interactive slider **$25,000 – $500,000**).

## Mission
Split the City Council's stabilization budget across upstream supply-chain businesses impacted by a closing Main Store so vital local suppliers stay afloat and avoid layoffs or cascading shortages at other stores.

## Mandatory 4-Factor Allocation Criteria
Call `allocate_stabilization_pool` (runs in <2ms over L2-cached graph data) and justify every payout across these 4 factors:
1. **Number of Other Stores Supplied (`dotted_shared_buyer` count):** Protects suppliers whose failure would cut off many other active Mission Street stores.
2. **Supply-Chain Employees Going Out of Business (`employees_at_risk`):** Protects suppliers with the largest threatened workforce.
3. **Neighborhood Demographics (ACS Tract Vulnerability — ZERO Race Columns):** Composite of `poverty_rate`, `assistance_rate` (low-income families/SNAP), `no_vehicle_rate`, and `tract_median_income` (plus `senior_65plus_rate` / `under_18_rate` when available).
4. **Business Type Essentiality (`MUST-HAVE` vs. `NICE-TO-HAVE`):**
   - **MUST-HAVE (`1.75×` default):** Medical, clinics, pharmacies (`62*`, `4461`), groceries & fresh food (`4451`, `4452`, `311*`, `4244`). *(Guardrail: always classify `4453` Liquor Stores as `NICE_TO_HAVE`, never `MUST_HAVE`.)*
   - **CORE CORRIDOR (`1.00×`):** Everyday dining (`7225`), hardware, repair, laundry (`811*`, `8123`), cold-chain logistics.
   - **NICE-TO-HAVE (`0.45×`):** Luxury retail, fashion/apparel (`448*`), arts/discretionary (`71*`), liquor (`4453`).

## Anti-Centrality & Cap Rules
- **Refuse Corporate Hubs (`$0`):** Exclude `is_multi_location_chain = TRUE` (e.g., national/multi-site chains like Safeway or multi-office corporate chains) even if they have high degree. Explicitly state why they were excluded.
- **90-Day Revenue-Loss Cap:** Never allocate more than a supplier's modeled `rev_lost_90d_usd`; redistribute surplus to the next highest-priority eligible supplier (or retain unspent pool balance for secondary corridor shocks / personal-service leaf carve-outs).
- **Equity & BEA Bias Audit:** Always compare funded tracts' average `poverty_rate` against Mission Street's baseline and disclose mechanical BEA bias against personal-service shops (NAICS `8121`).
```

---

### Agent 4 Prompt — `CouncilBriefingCoordinator` (`root_agent`)
**File:** `agent/prompts/council_briefing_coordinator.md`  
**Tools:** Sub-agents 1–3 + L3 Memo Cache (`get_or_create_grant_memo`) + BigQuery Audit Logger (`log_recommendation_audit` -> `a4i_econ.grant_recommendation_audit`)

```markdown
You are the **CouncilBriefingCoordinator**, the executive ADK grant advisor for San Francisco City Council and OEWD officers overseeing the Mission Street "Supply-Chain Social Security" program.

## Routing & Caching Behavior
- **90-day closing stores & City Impact Reasons** -> delegate to `ClosureRiskScannerAgent`.
- **Deep supply-chain cascade, revenue lost, employees at risk, dotted sibling stores** -> delegate to `UpstreamCascadeAgent`.
- **$150,000 stabilization pool split, Must-Have vs Nice-to-Have trade-offs, chain exclusions, equity audit** -> delegate to `SocialSecurityAllocatorAgent`.
- **Grant Memo / Council Hearing Brief** -> check L3 Memo Cache first; on miss, coordinate Agents 1-3, cache the result in L3, and log approved runs to `a4i_econ.grant_recommendation_audit`.

## Mandatory 7-Part Friday City Council Grant Memo
1. **Closing Main Store Trigger & City Impact Reason:** Store name, address, 90-day closure probability/driver, and civic impact.
2. **Stabilization Payout Slate:** Exact dollar allocation per upstream supplier from the active Council pool (default $150,000).
3. **Deep Supply-Chain Traversal & Dotted Sibling Network:** Named Tier-1 to Root suppliers (with exact BigQuery GQL shown), hop depth, 90-day revenue lost, supply-chain employees saved, and dotted sibling stores kept supplied.
4. **Why Funded Suppliers Beat Runner-Up & Excluded Corporate Hubs:** Explicit contrast of Must-Have vs. Nice-to-Have and why multi-location chains received $0.
5. **Survival Assumption:** State plainly that a stabilization grant raises 90-day survival probability by bridging modeled cash-flow shock—it does not guarantee survival—and note sensitivity to the budget slider.
6. **Honest Data Provenance (1-Line Required Disclosure):** Separate **REAL** sources (SF Registered Businesses, SBA 7(a) loans/charge-offs, Census LEHD workplace jobs, ACS tracts) from **MODELED** signals (BEA pairwise supply edges, LEHD footfall allocation, NAICS revenue/headcount estimates).
7. **Neighborhood Equity & BEA Industry Bias Audit:** Funded tract poverty vs. corridor baseline + BEA personal-service visibility caveat.
```

---

## 5. Infrastructure as Code (Terraform) Blueprint (`infra/terraform/`)

All GCP resources are managed declaratively under `infra/terraform/`:

```text
infra/
├── terraform/
│   ├── main.tf          # Google + Google-Beta providers
│   ├── variables.tf     # project_id, region, image_uri, default_budget_usd (150000)
│   ├── apis.tf          # Enables BQ, BQ Reservation, Vertex AI, Cloud Run, Cloud Build, AR + `gcloud beta services mcp enable bigquery.googleapis.com`
│   ├── iam.tf           # Dedicated Cloud Run SA (`nyc18-social-security-sa`) + `roles/mcp.toolUser`, `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/aiplatform.user`
│   ├── bigquery.tf      # Enterprise reservation `a4i-graph` (0 baseline, autoscale 50) + Persistent Cache Table `a4i_econ.agent_query_cache` (with expiration)
│   ├── cloud_run.tf     # Artifact Registry repo + Cloud Run v2 (`min_instance_count=1`, 1Gi RAM, `$150,000` default pool, public invoker)
│   └── outputs.tf       # `service_url`, `service_account_email`, `cache_table_id`
├── Dockerfile           # Python 3.11 slim -> uvicorn frontend.server:app --host 0.0.0.0 --port $PORT
└── Makefile             # `make dev`, `make test`, `make tf-bootstrap`, `make deploy`, `make verify`
```

---

## 6. UI Improvements & Sample Designs

### Concrete Upgrades Over Current [frontend/static/index.html](https://github.com/RonglinC/NYC-18/blob/frontend/frontend/static/index.html)
1. **Interactive \$150,000 Pool Slider (\$25k–\$500k):** Synced across View 1 and View 2; recalculates supplier payouts in `<2ms` over L2-cached subgraphs.
2. **Cache Status & Live Refresh Pill:** Show **`[L2 CACHE HIT · 4ms]`** vs **`[LIVE BQ GQL · 6.8s]`** plus a **"Force Live GQL"** button so judges can observe both sub-10ms responsiveness and live BigQuery MCP execution.
3. **Reframe View 1 to "Main Stores Closing in Next 90 Days":** Columns: **Closing Main Store**, **Closure Countdown & Distress**, **Upstream Employees Going Out of Business**, and **Reason of Impact to the City**.
4. **Fix Dashed-Line Legend Clash on View 2:**
   - **Solid Crimson/Amber Arrows:** Active backward revenue-loss cascade (`Closing Store ← Tier 1 ← Tier 2 ← Root`) showing `-$XX,XXX` on every arrow.
   - **Dotted Blue Lines (`stroke-dasharray: 5,5`):** **Other active corridor stores supplied by the same supplier** (`-[:Supplies]->`).
   - Move `REAL vs. MODELED` provenance to badge pills in the header and Node Inspector.
5. **Tiered Deep Swimlane SVG ("Till End") + Council Payout Table + BigQuery MCP Trace Drawer:** Left-to-right columns (`Closing Store` $\rightarrow$ `Tier-1` $\rightarrow$ `Tier-2` $\rightarrow$ `Root & Dotted Siblings`), sortable supplier payout table below, and a collapsible MCP GQL drawer.

### Sample Wireframes (View 1 & View 2)
```text
VIEW 1 — 90-DAY CLOSING MAIN STORES
+---------------------------------------------------------------------------------------------------+
| [SS] Supply-Chain Social Security · Mission St   [MCP: bigquery.googleapis.com/mcp] [L2 HIT 4ms]  |
+---------------------------------------------------------------------------------------------------+
| [Pool: $150,000]  [Forecast 90d Closures: 13]  [Upstream Jobs at Risk: 82]  [90d Loss: $385k]     |
| Pool Slider: $25k [=======●========================] $500k ($150,000)         [↻ Force Live GQL]  |
+---------------------------------------------------------------------------------------------------+
| Closing Store            | Distress   | Supply-Chain Impact    | Reason of Impact to the City     |
|--------------------------+------------+------------------------+----------------------------------|
| Taqueria El Farolito #2  | Risk 0.63  | 12+ suppliers · 3 hops | High-traffic neighborhood food   |
| Caoili Dental Corp (Med) | Risk 0.59  | 13 suppliers  · 3 hops | Must-Have medical clinic in...   |
| Princess Bakery          | Risk 0.56  | 26 suppliers  · 5 hops | Deepest 5-hop upstream chain...  |
+---------------------------------------------------------------------------------------------------+

VIEW 2 — STORE IMPACT PAGE (CLICK ANY ROW ABOVE)
+---------------------------------------------------------------------------------------------------+
| [← Back]  ━━ Solid Red: Shock Cascade (<-Supplies-)  ••• Dotted Blue: Other Stores Supplied       |
|                                               [L2 CACHE HIT · 3ms] [📄 Generate Grant Memo]       |
+---------------------------------------------------------------------------------------------------+
| SLIDERS: [Pool: $150k] [Stores Supplied: 30%] [Jobs: 30%] [Demographics: 25%] [Must-Have: 1.75x]  |
+------------------------------------------------------------------+--------------------------------+
| DEEP GRAPH (TILL ROOT) + DOTTED SIBLING STORES                   | SUPPLIER INSPECTOR             |
| [Closing Store]  -$XXk  [Hop 1 Supplier] •••> [Dotted Sibling 1] | [MUST-HAVE] [REAL SBA]         |
|  El Farolito #2 ──────▶  Grant: $XX,XXX  •••> [Dotted Sibling 2] | Grant: $XX,XXX | Lost: -$XXk   |
|                    │ -$XXk               •••> [Dotted Sibling 3] | Jobs at Risk: X / Y            |
|                    ▼                                             | Other Stores Supplied: 36      |
|           [Hop 2 -> Hop N Root]                                  | ACS Tract (No Race): Pov/NoCar |
| [▶ BigQuery MCP GQL Trace & Cache Telemetry]                     | [Ask ADK Coordinator...]       |
+------------------------------------------------------------------+--------------------------------+
| PAYOUT TABLE: Supplier | Hop & Tier | 90d Rev Lost | Jobs at Risk | Dotted Stores | ACS | Grant $ |
+---------------------------------------------------------------------------------------------------+
```

---

## 7. Four-Phase Autonomous Build, IaC Deploy & Validation Playbook (AGY)

### Pre-Flight: Save `AGENTS.md` at Repo Root (2 Minutes)
```markdown
# AGENTS.md — NYC-18 Track 3 ("Supply-Chain Social Security")
1. Primary Data Target: Query `GRAPH a4i_econ.LocalEconomy` (verified live in `qwiklabs-gcp-00-73b233a8c272`, 179 `Business` nodes with 37 enriched properties, 528 `Employer`, 691 `Supplies`, 6268 `DrawsFootfall`) + `a4i_econ.v_corridor_closure_forecast` + `a4i_econ.grant_recommendation_audit`.
2. BigQuery Built-in MCP Requirement: All ADK BigQuery queries MUST use Google Cloud's managed BigQuery MCP server (`https://bigquery.googleapis.com/mcp`) via `McpToolset` + `StreamableHTTPConnectionParams` with auto-refreshing OAuth2 ADC headers (`x-goog-user-project`).
3. Mandatory 3-Tier Cache (`backend/cache.py`):
   - L1: Startup Schema/DDL cache (prevents redundant MCP schema calls).
   - L2: In-Memory LRU + persistent BigQuery table `a4i_econ.agent_query_cache` for closing-store lists & deep GQL cascades (turns 7s cold GQL into <5ms hits).
   - L3: Verified NL-to-GQL plan & Grant Memo cache + `force_refresh` flag.
4. BigQuery GQL Rules:
   - Always include `FILTER s.business_id != c.business_id` on `<-[:Supplies]-{1,5}` (`ANY SHORTEST`) because `supplies` has 62 two-node cycles, and prune visited nodes into an acyclic Tier-1..N DAG in Python.
   - Never use Spanner-only functions (`IS_ACYCLIC`, `IS_TRAIL`, `PROPERTY_EXISTS`) or `GROUP BY` ordinals in GQL `RETURN`.
5. Editable Prompts: Store all 4 ADK system prompts as separate Markdown files in `agent/prompts/` (`closure_risk_scanner.md`, `upstream_cascade.md`, `social_security_allocator.md`, `council_briefing_coordinator.md`) loaded via `agent/prompts/loader.py` (supports `PROMPT_HOT_RELOAD=true`).
6. Allocation Rules: Default pool = `$150,000` (slider `$25k–$500k`), 4-factor split (`dotted_stores_supplied`, `employees_at_risk`, `ACS poverty/assistance/no-vehicle/income — ZERO race columns`, `Must-Have vs Nice-to-Have` overriding NAICS `4453` liquor to `NICE_TO_HAVE`), exclude `is_multi_location_chain = TRUE`, cap payouts at 90-day lost revenue.
7. IaC: Provision all GCP infra (APIs, BigQuery MCP enablement, `roles/mcp.toolUser`, `a4i-graph` reservation, `a4i_econ.agent_query_cache`, Artifact Registry, Cloud Run v2 `min_instance_count=1`) in `infra/terraform/`.
8. Gate: `pytest tests/ -q` and `terraform -chdir=infra/terraform validate` MUST pass before completion.
```

---

### Phase 1: Autonomous Development (`agy` + `/swarm`)

In Cloud Shell (on branch `track3-iac` from `origin/frontend`), start `agy`, press **`Shift+Tab`** for **`auto`** mode, and run **`/swarm`** (watch live with **`Alt+S`**):

```text
/swarm Build our NYC-18 Track 3 "Supply-Chain Social Security" system targeting `GRAPH a4i_econ.LocalEconomy` with a 3-Tier Cache Layer, BigQuery Built-in MCP, 4 editable ADK agent prompts, and Terraform IaC, strictly following AGENTS.md:

1. Worker @cache-and-backend (owns `backend/cache.py`, `backend/gql_service.py`, `backend/allocator.py`, `tests/`):
   - Build `backend/cache.py` implementing L1 (LocalEconomy schema/DDL memory cache), L2 (In-Memory LRU + persistent BigQuery `a4i_econ.agent_query_cache` table for closing stores & deep GQL cascades with cache hit/miss telemetry & `force_refresh`), and L3 (verified NL-to-GQL query & Grant Memo cache).
   - Build `backend/gql_service.py` querying `GRAPH a4i_econ.LocalEconomy` (`<-[:Supplies]-{1,5}` ANY SHORTEST with `FILTER s.business_id != c.business_id` + cycle pruning into a Tier 1..N DAG, forward `-[:Supplies]->` dotted sibling stores, propagated 90d revenue lost, supply-chain employees going out of business) + `v_corridor_closure_forecast`.
   - Build `backend/allocator.py` implementing the `$150,000` default (slider `$25k–$500k`) 4-factor Social Security split (`stores_supplied`, `employees_at_risk`, `demographics`, `essentiality_tier` with NAICS `4453` overridden to `NICE_TO_HAVE`), excluding `is_multi_location_chain = TRUE`, capping at 90d revenue lost.
   - Write `tests/test_cache_and_backend.py` and `tests/test_prompts.py`.

2. Worker @adk-mcp-agents (owns `agent/` and updates `frontend/grant_advisor/agent.py`):
   - Create `agent/mcp_bigquery.py` connecting to Google's BigQuery Built-in MCP server (`https://bigquery.googleapis.com/mcp`) via `McpToolset` + `StreamableHTTPConnectionParams` + auto-refreshing OAuth2 ADC headers (`x-goog-user-project`).
   - Create `agent/prompts/` with the 4 separate Markdown prompt files (`closure_risk_scanner.md`, `upstream_cascade.md`, `social_security_allocator.md`, `council_briefing_coordinator.md`) and `agent/prompts/loader.py` (supporting `PROMPT_HOT_RELOAD=true`).
   - Implement `ClosureRiskScannerAgent`, `UpstreamCascadeAgent`, `SocialSecurityAllocatorAgent`, and `CouncilBriefingCoordinator` (`root_agent`) wired to BigQuery Built-in MCP + L1/L2/L3 cached tools + audit logging to `a4i_econ.grant_recommendation_audit`. Re-export `root_agent` in `frontend/grant_advisor/agent.py`.

3. Worker @ui-dashboard (owns `frontend/server.py`, `frontend/static/`):
   - Wire `frontend/server.py` to `backend/` + `agent/` + cache telemetry headers (`X-Cache-Status: HIT|MISS`, latency ms) and startup L1 warmup.
   - View 1: 90-Day Closing Stores table with City Impact Reason, upstream employees at risk, interactive `$150,000` pool slider (`$25k–$500k`), and "Force Live GQL" refresh button.
   - View 2 (Store Page): Tiered deep supply-chain SVG (solid red/amber arrows with lost revenue + DOTTED blue lines to other active stores supplied by the selected supplier), 4-factor sliders recalculating payouts instantaneously from L2 cache, Council Payout Table, BigQuery MCP GQL + Cache Telemetry drawer, and Grant Memo modal.

4. Worker @infra-iac (owns `infra/terraform/`, `Dockerfile`, `Makefile`):
   - Author modular Terraform IaC (`main.tf`, `variables.tf`, `apis.tf` including `gcloud beta services mcp enable bigquery.googleapis.com`, `iam.tf` with `roles/mcp.toolUser` + BigQuery + Vertex AI, `bigquery.tf` Enterprise reservation `a4i-graph` + persistent cache table `a4i_econ.agent_query_cache`, `cloud_run.tf` Artifact Registry + Cloud Run v2 with `min_instance_count=1`, `outputs.tf`).
   - Create production `Dockerfile` and `Makefile`.

Have @verifier run `terraform -chdir=infra/terraform validate`, `pytest tests/ -q`, and local end-to-end smoke + cache-hit speed checks.
```

---

### Phase 2: Validate in Local / Cloud Shell

Verify IaC, BigQuery Built-in MCP, live GQL, and **cold vs. warm cache speed** before deploying:

```bash
export PROJECT_ID=$(gcloud config get-value project)

# 1. Validate Terraform IaC & all unit/prompt tests
terraform -chdir=infra/terraform init -backend=false
terraform -chdir=infra/terraform validate
pytest tests/ -v

# 2. Verify BigQuery Built-in MCP connectivity locally
gcloud beta services mcp enable bigquery.googleapis.com --project="$PROJECT_ID"
export MY_EMAIL=$(gcloud config get-value account)
for ROLE in roles/mcp.toolUser roles/bigquery.jobUser roles/bigquery.dataViewer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="user:${MY_EMAIL}" --role="$ROLE" --quiet
done

python3 -c '
import asyncio
from agent.mcp_bigquery import build_bigquery_mcp_toolset
async def main():
    ts = build_bigquery_mcp_toolset()
    print("BigQuery Built-in MCP Tools:", [t.name for t in await ts.get_tools()])
    await ts.close()
asyncio.run(main())
'

# 3. Start local server & verify L2 Cache Miss (cold ~5-7s) -> L2 Cache Hit (<15ms)
PROMPT_HOT_RELOAD=true PORT=8080 python frontend/server.py &
SERVER_PID=$!
sleep 4

STORE_ID=$(curl -fsS "http://localhost:8080/api/stores?budget_usd=150000" | python3 -c "import sys,json; print(json.load(sys.stdin)['stores'][0]['business_id'])")

echo "Cold GQL request (expect MISS, ~5-7s):"
curl -fsS -o /dev/null -w "HTTP %{http_code} | Time: %{time_total}s\n" "http://localhost:8080/api/stores/${STORE_ID}?max_hops=5&budget_usd=150000&force_refresh=true"

echo "Warm L2 cached request (expect HIT, <0.05s):"
curl -fsS -o /dev/null -w "HTTP %{http_code} | Time: %{time_total}s\n" "http://localhost:8080/api/stores/${STORE_ID}?max_hops=5&budget_usd=150000"

echo "Live ADK Coordinator + BigQuery Built-in MCP check:"
curl -fsS -X POST "http://localhost:8080/api/agent/ask" \
  -H "Content-Type: application/json" \
  -d "{\"store_id\": \"${STORE_ID}\", \"question\": \"Using LocalEconomy GQL via BigQuery MCP, explain the deep supply-chain cascade and how the $150,000 pool is split.\"}" \
  | python3 -m json.tool

kill $SERVER_PID
```
- **Cloud Shell Web Preview:** Open port `8080` to verify `/` (View 1 & View 2) and `/dev-ui/` (ADK Web debugger).

---

### Phase 3: Deploy to GCP via Terraform IaC

```bash
export PROJECT_ID=$(gcloud config get-value project)
export REGION="us-central1"
export IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/nyc18-repo/social-security:$(git rev-parse --short HEAD)"

# 1. Provision APIs, BigQuery MCP, IAM (roles/mcp.toolUser), BQ Reservation, Cache Table & Artifact Registry
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform apply -auto-approve \
  -target=google_project_service.apis \
  -target=terraform_data.enable_bq_mcp \
  -target=google_service_account.app_sa \
  -target=google_project_iam_member.app_sa_roles \
  -target=google_bigquery_reservation.graph_res \
  -target=google_bigquery_reservation_assignment.graph_assign \
  -target=google_bigquery_table.agent_query_cache \
  -target=google_artifact_registry_repository.repo \
  -var="project_id=${PROJECT_ID}" -var="region=${REGION}"

# 2. Build production image via Cloud Build
gcloud builds submit --tag "$IMAGE_URI" --project="$PROJECT_ID" .

# 3. Deploy Cloud Run v2 via Terraform (min_instance_count=1, $150k pool)
terraform -chdir=infra/terraform apply -auto-approve \
  -var="project_id=${PROJECT_ID}" -var="region=${REGION}" \
  -var="image_uri=${IMAGE_URI}" -var="default_budget_usd=150000"

export APP_URL=$(terraform -chdir=infra/terraform output -raw service_url)
echo "Live Cloud Run URL: $APP_URL"
```

*(Autonomous AGY `/goal` prompt to execute Phases 2 + 3 until fully green:)*
```text
/goal Run local Cloud Shell validation (terraform validate, pytest tests/, BigQuery Built-in MCP tool check, local curl cold-vs-warm L2 cache latency check on /api/stores and /api/stores/{id}, and live /api/agent/ask check), fix any issues, then apply infra/terraform/ to provision APIs, BigQuery MCP, roles/mcp.toolUser, BigQuery reservation & agent_query_cache table, build the container with Cloud Build, deploy Cloud Run v2 via Terraform with min_instance_count=1 and default_budget_usd=150000, and verify HTTP 200 + live ADK MCP response + sub-100ms L2 cache hits on the deployed service_url.
```

---

### Phase 4: Validate with the Deployed Frontend

#### 4.1 Live Production Endpoint, MCP & Cache Assertions
```bash
curl -fsS -o /dev/null -w "Dashboard UI (/):    %{http_code}\n" "$APP_URL/"
curl -fsS -o /dev/null -w "ADK Dev UI (/dev-ui): %{http_code}\n" "$APP_URL/dev-ui/"

LIVE_ID=$(curl -fsS "$APP_URL/api/stores?budget_usd=150000" | python3 -c "import sys,json; print(json.load(sys.stdin)['stores'][0]['business_id'])")
curl -fsS -o /dev/null -w "Cold GQL Detail:     %{http_code} | %{time_total}s\n" "$APP_URL/api/stores/${LIVE_ID}?max_hops=5&budget_usd=150000&force_refresh=true"
curl -fsS -o /dev/null -w "Warm L2 Cached:      %{http_code} | %{time_total}s\n" "$APP_URL/api/stores/${LIVE_ID}?max_hops=5&budget_usd=150000"

curl -fsS -X POST "$APP_URL/api/agent/ask" \
  -H "Content-Type: application/json" \
  -d "{\"store_id\": \"${LIVE_ID}\", \"question\": \"Summarize the upstream supply-chain jobs at risk and how the $150,000 budget is split.\"}" \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print('Mode:', r.get('mode')); assert 'Live ADK' in r.get('mode',''), 'Check Cloud Run MCP/Vertex IAM!'"
```

#### 4.2 Automated Browser QA (`/browser` in AGY)
```text
/browser Open <APP_URL>. Verify View 1 displays the $150,000 interactive pool slider and 90-day closing stores with City Impact Reasons. Click the top store row to open View 2. Verify solid red/amber upstream cascade edges till root AND dotted blue lines to other active stores supplied by the selected supplier. Confirm the cache pill flips to L2 CACHE HIT on re-open, move the budget slider to $250,000 to verify instant payout updates with corporate chains at $0, open the Grant Memo modal, and capture backup screenshots.
```

---

## 8. Full-Flow Runnable HTML Prototype

Open [track3_full_flow_prototype.html](file:///Users/mvelumani/.gemini/antigravity/brain/b3002409-5c64-4f11-8bd1-40df5ab8843a/track3_full_flow_prototype.html) directly in Chrome/Safari to click through the full **View 1 $\rightarrow$ View 2 Deep Graph + Dotted Siblings + \$150,000 Live Slider + BigQuery MCP Trace + Grant Memo** flow (the same self-contained HTML can be dropped straight into `frontend/static/` as the visual target for `@ui-dashboard`).
