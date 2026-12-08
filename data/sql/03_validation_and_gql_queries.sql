-- ============================================================================
-- 03_validation_and_gql_queries.sql
-- Validation checks + core BigQuery GQL/SQL query templates for the ADK agent
-- and dashboard over `a4i_econ.businesses_enriched` and `a4i_econ.LocalEconomy`.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 0. VALIDATION: Verify 100% unique element keys and zero nulls
-- ----------------------------------------------------------------------------
SELECT 'businesses_enriched (business_id)' AS tbl, COUNT(*) AS total_rows, COUNT(DISTINCT business_id) AS distinct_keys, COUNTIF(business_id IS NULL) AS null_keys FROM a4i_econ.businesses_enriched
UNION ALL
SELECT 'employer_blocks (block_id)', COUNT(*), COUNT(DISTINCT block_id), COUNTIF(block_id IS NULL) FROM a4i_econ.employer_blocks
UNION ALL
SELECT 'supplies (edge_id)', COUNT(*), COUNT(DISTINCT edge_id), COUNTIF(edge_id IS NULL) FROM a4i_econ.supplies
UNION ALL
SELECT 'draws_footfall_from (edge_id)', COUNT(*), COUNT(DISTINCT edge_id), COUNTIF(edge_id IS NULL) FROM a4i_econ.draws_footfall_from;


-- ----------------------------------------------------------------------------
-- 1. Q1: "If I fund nobody, which of these eleven closures does the most damage?"
--    Uses GRAPH_TABLE + ANY SHORTEST to avoid double-counting exposed businesses.
-- ----------------------------------------------------------------------------
WITH candidates AS (
  -- Replace with `WHERE business_id IN ('id1', ..., 'id11')` for a specific queue
  SELECT *
  FROM a4i_econ.businesses_enriched
  ORDER BY distress_score DESC
  LIMIT 11
),
downstream AS (
  SELECT
    root_id,
    COUNT(DISTINCT affected_id) AS downstream_businesses_2hop,
    SUM(affected_jobs) AS downstream_jobs_exposed
  FROM GRAPH_TABLE (
    a4i_econ.LocalEconomy
    MATCH ANY SHORTEST (seed:Business)-[:Supplies]->{1,2}(affected:Business)
    COLUMNS (
      seed.business_id AS root_id,
      affected.business_id AS affected_id,
      affected.est_employees AS affected_jobs
    )
  )
  GROUP BY root_id
),
upstream AS (
  SELECT
    root_id,
    COUNT(DISTINCT supplier_id) AS upstream_suppliers_2hop,
    SUM(supplier_jobs) AS upstream_jobs_exposed
  FROM GRAPH_TABLE (
    a4i_econ.LocalEconomy
    MATCH ANY SHORTEST (seed:Business)<-[:Supplies]-{1,2}(supplier:Business)
    COLUMNS (
      seed.business_id AS root_id,
      supplier.business_id AS supplier_id,
      supplier.est_employees AS supplier_jobs
    )
  )
  GROUP BY root_id
)
SELECT
  c.business_id,
  c.name,
  c.naics4,
  c.distress_score,
  c.essentiality_tier,
  c.local_alternatives,
  ROUND(c.poverty_rate, 3) AS tract_poverty,
  c.est_employees AS direct_jobs,
  COALESCE(d.downstream_businesses_2hop, 0) AS downstream_businesses_2hop,
  COALESCE(u.upstream_suppliers_2hop, 0) AS upstream_suppliers_2hop,
  c.est_employees
    + COALESCE(d.downstream_jobs_exposed, 0)
    + COALESCE(u.upstream_jobs_exposed, 0) AS total_jobs_exposed,
  ROUND(
    c.essentiality_weight
    * (c.est_employees + COALESCE(d.downstream_jobs_exposed, 0) + 0.5 * COALESCE(u.upstream_jobs_exposed, 0))
    * (1 + COALESCE(c.poverty_rate, 0) + COALESCE(c.no_vehicle_rate, 0)),
    1
  ) AS no_funding_damage_score
FROM candidates c
LEFT JOIN downstream d ON d.root_id = c.business_id
LEFT JOIN upstream u   ON u.root_id = c.business_id
ORDER BY no_funding_damage_score DESC;


-- ----------------------------------------------------------------------------
-- 2. Q2: "Show me why this one and not that one." (Exact paths & link strengths)
-- ----------------------------------------------------------------------------
GRAPH a4i_econ.LocalEconomy
MATCH (a:Business WHERE a.name IN ('Store A', 'Store B'))
      -[e1:Supplies]->(b:Business)
RETURN
  a.name AS seed,
  b.name AS hop1_business,
  e1.intensity AS link_strength,
  e1.metres AS distance_m,
  b.distress_score AS hop1_distress
ORDER BY seed, link_strength DESC;


-- ----------------------------------------------------------------------------
-- 3. Q3: "Are any downstream businesses already fragile?" (Traversal + SBA loans)
-- ----------------------------------------------------------------------------
GRAPH a4i_econ.LocalEconomy
MATCH ANY SHORTEST (seed:Business WHERE seed.name = 'Store A')
      -[:Supplies]->{1,2}(affected:Business)
RETURN
  affected.name,
  affected.naics4,
  affected.distress_score,
  affected.sba_loan_status,
  affected.sba_charged_off,
  affected.sba_total_approval_usd,
  affected.poverty_rate,
  affected.essentiality_tier
ORDER BY affected.distress_score DESC;


-- ----------------------------------------------------------------------------
-- 4. Q4: "Nobody at the far end applied. Should they have?" (Unseen exposure)
-- ----------------------------------------------------------------------------
GRAPH a4i_econ.LocalEconomy
MATCH ANY SHORTEST (seed:Business WHERE seed.name = 'Store A')
      -[:Supplies]->{1,2}(affected:Business)
FILTER NOT affected.business_id IN ('applicant_id_1', 'applicant_id_2')
   AND affected.distress_score >= 0.60
RETURN
  affected.business_id,
  affected.name,
  affected.essentiality_tier,
  affected.distress_score,
  affected.est_employees,
  affected.poverty_rate
ORDER BY affected.distress_score DESC;


-- ----------------------------------------------------------------------------
-- 5. Q6: "Whose neighborhood does this help?" (Tract Equity & Industry Audit)
-- ----------------------------------------------------------------------------
SELECT
  IF(business_id IN ('funded_id_1', 'funded_id_2'), 'Funded Grantees', 'Corridor Average') AS grp,
  COUNT(*) AS businesses,
  ROUND(AVG(poverty_rate), 4) AS avg_poverty,
  ROUND(AVG(no_vehicle_rate), 4) AS avg_no_vehicle,
  ROUND(AVG(assistance_rate), 4) AS avg_assistance,
  ROUND(AVG(tract_median_income), 0) AS avg_median_income
FROM a4i_econ.businesses_enriched
GROUP BY grp;


-- ----------------------------------------------------------------------------
-- 6. Backward Upstream Supply-Chain Cascade + Forward Dotted Sibling Stores
-- ----------------------------------------------------------------------------
-- 6a. Backward cascade from a closing store to Root suppliers (1..5 hops)
GRAPH a4i_econ.LocalEconomy
MATCH p = ANY SHORTEST
  (closing:Business WHERE closing.distress_score >= 0.70)
  <-[:Supplies]-{1,5}(supplier:Business)
RETURN TO_JSON(p) AS paths
LIMIT 40;

-- 6b. Forward dotted sibling stores supplied by a specific supplier
GRAPH a4i_econ.LocalEconomy
MATCH (supplier:Business WHERE supplier.business_id = 'PUT_SUPPLIER_ID_HERE')
      -[e:Supplies]->(sibling:Business)
RETURN
  supplier.name AS supplier_name,
  sibling.business_id AS sibling_id,
  sibling.name AS sibling_name,
  e.intensity AS bea_intensity,
  e.metres AS distance_m
ORDER BY e.intensity DESC;
