-- ============================================================================
-- 01_create_businesses_enriched.sql
-- Builds the unified node table `a4i_econ.businesses_enriched` (1 row per
-- business_id) by combining the 6 base tables loaded by demographics_data.ipynb:
--   1. a4i_econ.businesses          (REAL: SF Open Data Registered Businesses)
--   2. a4i_econ.tract_demographics  (REAL: ACS 2020 5-yr, zero race columns)
--   3. a4i_econ.borrowed_from       (REAL: SBA 7(a) loans & charge-offs)
--   4. a4i_econ.employer_blocks     (REAL: LEHD/LODES workplace blocks)
--   5. a4i_econ.supplies            (MODELED pairing / REAL BEA direct coeff)
--   6. a4i_econ.draws_footfall_from (MODELED pairing / REAL LEHD job counts)
-- ============================================================================

CREATE OR REPLACE TABLE a4i_econ.businesses_enriched AS
WITH nearest_tract AS (
  SELECT
    b.business_id,
    eb.tract AS geo_id,
    ROW_NUMBER() OVER (
      PARTITION BY b.business_id
      ORDER BY ST_DISTANCE(ST_GEOGPOINT(b.longitude, b.latitude), ST_GEOGPOINT(eb.lon, eb.lat))
    ) AS rn
  FROM a4i_econ.businesses b
  CROSS JOIN (SELECT DISTINCT tract, lat, lon FROM a4i_econ.employer_blocks) eb
),
chain_check AS (
  SELECT
    UPPER(TRIM(legal_name)) AS norm_legal,
    COUNT(*) > 1 AS is_multi_location_chain
  FROM a4i_econ.businesses
  GROUP BY 1
),
sba_agg AS (
  SELECT
    business_id,
    ANY_VALUE(loan_status) AS sba_loan_status,
    LOGICAL_OR(charged_off) AS sba_charged_off,
    SUM(gross_approval) AS sba_total_approval_usd
  FROM a4i_econ.borrowed_from
  GROUP BY business_id
),
supply_in AS (
  SELECT
    buyer_id AS business_id,
    COUNT(*) AS num_suppliers,
    MAX(intensity) AS max_supplier_intensity
  FROM a4i_econ.supplies
  GROUP BY buyer_id
),
supply_out AS (
  SELECT
    supplier_id AS business_id,
    COUNT(DISTINCT buyer_id) AS other_stores_supplied_count,
    SUM(intensity) AS total_downstream_intensity
  FROM a4i_econ.supplies
  GROUP BY supplier_id
),
footfall_in AS (
  SELECT
    business_id,
    SUM(worker_share) AS total_worker_share,
    MAX(worker_share) AS top_block_worker_share
  FROM a4i_econ.draws_footfall_from
  GROUP BY business_id
),
local_comp AS (
  SELECT
    a.business_id,
    COUNT(b.business_id) AS local_competitors
  FROM a4i_econ.businesses a
  LEFT JOIN a4i_econ.businesses b
    ON a.naics4 = b.naics4
   AND a.business_id != b.business_id
   AND ST_DISTANCE(ST_GEOGPOINT(a.longitude, a.latitude), ST_GEOGPOINT(b.longitude, b.latitude)) <= 500
  GROUP BY a.business_id
),
naics_counts AS (
  SELECT naics4, COUNT(*) AS same_naics_corridor_count
  FROM a4i_econ.businesses
  GROUP BY naics4
),
base AS (
  SELECT
    -- Core identity & location (REAL: SF Open Data)
    b.business_id,
    b.name,
    b.legal_name,
    b.address,
    b.zip,
    b.naics,
    b.naics4,
    b.corridor,
    b.latitude,
    b.longitude,

    -- Neighborhood demographics (REAL: ACS 2020 5-yr, zero race columns)
    nt.geo_id AS tract_geoid,
    td.total_pop AS tract_total_pop,
    td.median_income AS tract_median_income,
    ROUND(td.poverty_rate, 4) AS poverty_rate,
    ROUND(td.assistance_rate, 4) AS assistance_rate,
    ROUND(td.no_vehicle_rate, 4) AS no_vehicle_rate,

    -- SBA loan outcomes (REAL: SBA 7(a) FOIA)
    COALESCE(sa.sba_loan_status, 'NONE') AS sba_loan_status,
    COALESCE(sa.sba_charged_off, FALSE) AS sba_charged_off,
    COALESCE(sa.sba_total_approval_usd, 0.0) AS sba_total_approval_usd,

    -- Network & market structure (MODELED: BEA / LEHD + SF Registry)
    COALESCE(cc.is_multi_location_chain, FALSE) AS is_multi_location_chain,
    COALESCE(si.num_suppliers, 0) AS num_suppliers,
    ROUND(COALESCE(si.max_supplier_intensity, 0.0), 4) AS max_supplier_intensity,
    COALESCE(so.other_stores_supplied_count, 0) AS other_stores_supplied_count,
    ROUND(COALESCE(so.total_downstream_intensity, 0.0), 4) AS total_downstream_intensity,
    (COALESCE(si.num_suppliers, 0) = 0 AND COALESCE(so.other_stores_supplied_count, 0) > 0) AS is_root_supplier,
    IF(COALESCE(so.other_stores_supplied_count, 0) > 0, 'upstream_supplier', 'corridor_leaf') AS node_role,
    ROUND(COALESCE(fi.total_worker_share, 0.0), 2) AS total_worker_share,
    ROUND(COALESCE(fi.top_block_worker_share, 0.0), 2) AS top_block_worker_share,
    COALESCE(lc.local_competitors, 0) AS local_competitors,
    GREATEST(COALESCE(nc.same_naics_corridor_count, 1) - 1, 0) AS local_alternatives,

    -- Essentiality classification (Rule-based from REAL naics4)
    CASE
      WHEN LEFT(b.naics4, 3) IN ('311', '312', '445', '446', '621', '622', '623', '624') THEN 'MUST_HAVE'
      WHEN LEFT(b.naics4, 3) IN ('448', '451', '711', '713') OR b.naics4 = '8121' THEN 'NICE_TO_HAVE'
      ELSE 'CORE_CORRIDOR'
    END AS essentiality_tier,
    CASE
      WHEN LEFT(b.naics4, 3) IN ('311', '312', '445', '446', '621', '622', '623', '624') THEN 1.75
      WHEN LEFT(b.naics4, 3) IN ('448', '451', '711', '713') OR b.naics4 = '8121' THEN 0.50
      ELSE 1.00
    END AS essentiality_weight,
    CASE
      WHEN LEFT(b.naics4, 3) IN ('311', '312', '445') THEN 'Food Manufacturing & Groceries'
      WHEN LEFT(b.naics4, 3) IN ('446', '621', '622', '623', '624') THEN 'Medical, Pharmacy & Care'
      WHEN LEFT(b.naics4, 3) = '722' THEN 'Food Service & Dining'
      WHEN LEFT(b.naics4, 3) IN ('448', '451', '711', '713') OR b.naics4 = '8121' THEN 'Discretionary Retail, Arts & Personal'
      ELSE 'Core Corridor Services & Trade'
    END AS essentiality_category,

    -- Financial & headcount proxies (MODELED: NAICS benchmarks)
    CASE
      WHEN LEFT(b.naics4, 2) IN ('31', '32', '33') THEN 15
      WHEN LEFT(b.naics4, 3) IN ('722', '445') THEN 12
      WHEN LEFT(b.naics4, 2) IN ('62', '54') THEN 9
      ELSE 6
    END AS est_employees,
    CASE
      WHEN LEFT(b.naics4, 2) IN ('31', '32', '33') THEN 1200000
      WHEN LEFT(b.naics4, 3) = '445' THEN 1100000
      WHEN LEFT(b.naics4, 3) = '722' THEN 850000
      WHEN LEFT(b.naics4, 2) IN ('62', '54') THEN 950000
      ELSE 550000
    END AS est_annual_revenue_usd,
    'MODELED_NAICS_PROXY' AS financials_provenance
  FROM a4i_econ.businesses b
  LEFT JOIN nearest_tract nt ON b.business_id = nt.business_id AND nt.rn = 1
  LEFT JOIN a4i_econ.tract_demographics td ON nt.geo_id = td.geo_id
  LEFT JOIN chain_check cc ON UPPER(TRIM(b.legal_name)) = cc.norm_legal
  LEFT JOIN sba_agg sa ON b.business_id = sa.business_id
  LEFT JOIN supply_in si ON b.business_id = si.business_id
  LEFT JOIN supply_out so ON b.business_id = so.business_id
  LEFT JOIN footfall_in fi ON b.business_id = fi.business_id
  LEFT JOIN local_comp lc ON b.business_id = lc.business_id
  LEFT JOIN naics_counts nc ON b.naics4 = nc.naics4
),
ranked AS (
  SELECT
    *,
    ROUND(0.30 * PERCENT_RANK() OVER (ORDER BY COALESCE(poverty_rate, 0)), 3) AS contrib_poverty,
    ROUND(0.20 * PERCENT_RANK() OVER (ORDER BY max_supplier_intensity), 3) AS contrib_supplier_conc,
    ROUND(0.20 * PERCENT_RANK() OVER (ORDER BY top_block_worker_share), 3) AS contrib_footfall_conc,
    ROUND(0.15 * PERCENT_RANK() OVER (ORDER BY local_competitors), 3) AS contrib_competition,
    ROUND(0.15 * PERCENT_RANK() OVER (ORDER BY COALESCE(no_vehicle_rate, 0)), 3) AS contrib_no_vehicle
  FROM base
)
SELECT
  *,
  -- Relative closure-vulnerability index in [0.0, 1.0]
  IF(
    sba_charged_off,
    1.0,
    ROUND(
      contrib_poverty
      + contrib_supplier_conc
      + contrib_footfall_conc
      + contrib_competition
      + contrib_no_vehicle,
      3
    )
  ) AS distress_score,
  -- Human-readable breakdown so the agent & UI can explain the exact score
  IF(
    sba_charged_off,
    'SBA 7(a) loan charged off (hard override to 1.0)',
    CONCAT(
      'Poverty ', CAST(ROUND(COALESCE(poverty_rate, 0) * 100, 1) AS STRING), '% (+', CAST(contrib_poverty AS STRING), '), ',
      'Max Supplier Intensity ', CAST(max_supplier_intensity AS STRING), ' (+', CAST(contrib_supplier_conc AS STRING), '), ',
      'Top Block Footfall Share ', CAST(top_block_worker_share AS STRING), ' (+', CAST(contrib_footfall_conc AS STRING), '), ',
      CAST(local_competitors AS STRING), ' Local NAICS Competitors (+', CAST(contrib_competition AS STRING), '), ',
      'No-Vehicle ', CAST(ROUND(COALESCE(no_vehicle_rate, 0) * 100, 1) AS STRING), '% (+', CAST(contrib_no_vehicle AS STRING), ')'
    )
  ) AS distress_explanation
FROM ranked;
