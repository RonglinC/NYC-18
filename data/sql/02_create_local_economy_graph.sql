-- ============================================================================
-- 02_create_local_economy_graph.sql
-- Declares the BigQuery Property Graph `a4i_econ.LocalEconomy` over:
--   Nodes: a4i_econ.businesses_enriched (Business), a4i_econ.employer_blocks (Employer)
--   Edges: a4i_econ.supplies (Supplies: supplier -> buyer),
--          a4i_econ.draws_footfall_from (DrawsFootfall: employer_block -> business)
--
-- BigQuery Property Graph Rules:
--   1. Element table names MUST be dataset-qualified and UNBACKTICKED (a4i_econ.table).
--   2. REFERENCES table names MUST be UNQUALIFIED (businesses_enriched, employer_blocks).
--   3. Requires an Enterprise / Enterprise Plus reservation on the project.
-- ============================================================================

CREATE OR REPLACE PROPERTY GRAPH a4i_econ.LocalEconomy
  NODE TABLES (
    a4i_econ.businesses_enriched
      KEY (business_id)
      LABEL Business
      PROPERTIES ALL COLUMNS,
    a4i_econ.employer_blocks
      KEY (block_id)
      LABEL Employer
      PROPERTIES (block_id, tract, jobs)
  )
  EDGE TABLES (
    a4i_econ.supplies
      KEY (edge_id)
      SOURCE KEY (supplier_id) REFERENCES businesses_enriched (business_id)
      DESTINATION KEY (buyer_id) REFERENCES businesses_enriched (business_id)
      LABEL Supplies
      PROPERTIES (intensity, metres),
    a4i_econ.draws_footfall_from
      KEY (edge_id)
      SOURCE KEY (block_id) REFERENCES employer_blocks (block_id)
      DESTINATION KEY (business_id) REFERENCES businesses_enriched (business_id)
      LABEL DrawsFootfall
      PROPERTIES (worker_share, metres)
  );
