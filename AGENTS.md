# AGENTS.md — NYC-18 Track 3 ("Supply-Chain Social Security")

## Architecture & Source of Truth
- **GCP Project:** `qwiklabs-gcp-00-73b233a8c272` (read from `GOOGLE_CLOUD_PROJECT` / `gcloud config get-value project`).
- **Dataset:** `a4i_econ` (US). **Primary Property Graph:** `GRAPH a4i_econ.LocalEconomy`.
- **Bonus Views/Tables:** `a4i_econ.v_corridor_closure_forecast` (`AI.FORECAST`), `a4i_econ.grant_recommendation_audit`, `a4i_econ.agent_query_cache`.

## Managed MCP Server Requirement
- All ADK BigQuery queries consume Google Cloud's **BigQuery Built-in MCP Server** (`https://bigquery.googleapis.com/mcp`) via `McpToolset` + `StreamableHTTPConnectionParams` with auto-refreshing OAuth2 ADC headers (`x-goog-user-project`).

## BigQuery Property Graph GQL Rules (CRITICAL)
1. Never use Spanner-only functions (`IS_ACYCLIC`, `IS_TRAIL`, `PROPERTY_EXISTS`) or `GROUP BY` ordinals in GQL `RETURN`.
2. `Supplies` runs `supplier_id -> buyer_id`. Upstream supply-chain cascade from a closing store MUST walk **backward** (`<-[:Supplies]-{1,5}` with `ANY SHORTEST`) and include **`FILTER s.business_id != c.business_id`** (because `supplies` contains 62 two-node cycles). Prune visited nodes into an acyclic Tier-1..N DAG in Python.
3. Dotted sibling stores supplied by each upstream supplier traverse **forward**: `(s:Business)-[r:Supplies]->(sib:Business) FILTER sib.business_id != @store_id AND sib.business_id != s.business_id`.

## 3-Tier Cache Layer (`backend/cache.py`)
- **L1:** Startup `LocalEconomy` schema/DDL memory cache (prevents redundant MCP schema introspection).
- **L2:** In-Memory LRU + persistent BigQuery `a4i_econ.agent_query_cache` for closing-store lists & deep GQL cascades (turns ~7s cold GQL into `<10ms` hits).
- **L3:** Verified NL-to-GQL query & Council Grant Memo cache with `force_refresh` bypass.

## Editable Agent Prompts
- All 4 ADK system prompts live as standalone Markdown files in `agent/prompts/` (`closure_risk_scanner.md`, `upstream_cascade.md`, `social_security_allocator.md`, `council_briefing_coordinator.md`) loaded by `agent/prompts/loader.py` (`PROMPT_HOT_RELOAD=true` supported locally).

## Allocation & Responsible-AI Guardrails
- Default pool: `$150,000` (interactive slider `$25,000`–`$500,000`).
- 4-factor split: `# other stores supplied`, `employees at risk`, `ACS tract demographics (zero race/ethnicity inputs)`, and `Must-Have vs. Nice-to-Have` essentiality (override NAICS `4453` liquor to `NICE_TO_HAVE`).
- Exclude `is_multi_location_chain = TRUE` ($0 grant) and cap payouts at each supplier's 90-day lost revenue.

## Infrastructure as Code & Verification
- All GCP infrastructure lives in `infra/terraform/` (`terraform validate` must pass).
- Run `.venv/bin/pytest tests/ -q` after every backend or agent change.
