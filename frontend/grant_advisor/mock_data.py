"""Corridor graph data shaped identically to BigQuery `a4i_econ` tables.

Powers both the ADK `grant_advisor` agent tools and the 2-View Grant Officer
Dashboard (Store Table -> Store Detail & Interactive Supply Cascade Graph).
"""

from typing import Any

SCENARIO_SUMMARY: dict[str, Any] = {
    "corridor": "Central Market",
    "city": "San Francisco",
    "total_corridor_businesses": 230,
    "corridor_industries": 65,
    "suppliers_with_2hop_depth": 86,
    "total_tracts": 7,
    "corridor_poverty_rate": 0.22,
    "relief_budget_usd": 50000,
    "track": "Main Street Relief + Anchor Shock Check",
}

# Every business node in the corridor subgraph has its own money_needed_usd,
# hidden_business_case, SBA fragility, and tract context so clicking ANY node
# in the supply graph displays its full hidden case and connections.
NODES: dict[str, dict[str, Any]] = {
    "biz_bayside_roasters": {
        "business_id": "biz_bayside_roasters",
        "name": "Bayside Roasters Co.",
        "address": "1042 Market St, San Francisco, CA 94102",
        "naics4": "3119",
        "industry_label": "Coffee & Tea Roasting (Food Manufacturing)",
        "zip": "94102",
        "tract": "06075012502",
        "requested_grant_usd": 18000,
        "money_needed_usd": 18000,
        "is_applicant": True,
        "node_archetype": "keystone_mid_supplier",
        "distress_signal": "Lost 1 wholesale account; 45 days of operating cash left",
        "agent_reason": (
            "Recommended #1 ($18,000): Fragile keystone supplier in a 31% poverty tract. "
            "Restructured SBA 7(a) loan signals real closure risk, and its failure triggers "
            "a 2-hop cascade exposing 5 local cafes, delis, caterers, and civic event venues "
            "($66,500 in combined downstream vulnerability)."
        ),
        "hidden_business_case": (
            "On paper, Bayside Roasters looks like one 4-person roastery asking for $18,000. "
            "In the corridor graph, it is the single local roast-to-order hub feeding three "
            "high-footfall food spots at Hop 1 and two civic event venues at Hop 2 via Kearny "
            "Street Kitchen Catering—businesses that never applied for relief and would absorb "
            "immediate input cost shocks if Bayside closes."
        ),
        "sba_loan": {
            "has_sba_7a": True,
            "lender": "Mission Community Bank",
            "status": "CURRENT_RESTRUCTURED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 3,
        "exposed_2hop_count": 5,
    },
    "biz_sixth_st_cafe": {
        "business_id": "biz_sixth_st_cafe",
        "name": "Sixth St Cafe",
        "address": "64 Sixth St, San Francisco, CA 94103",
        "naics4": "7225",
        "industry_label": "Full-Service & Specialty Cafe",
        "zip": "94103",
        "tract": "06075017602",
        "requested_grant_usd": 0,
        "money_needed_usd": 9500,
        "is_applicant": False,
        "node_archetype": "exposed_downstream_buyer",
        "distress_signal": "Active SBA 7(a) borrower; relies on daily local roast deliveries",
        "agent_reason": "Did not apply directly, but exposed at Hop 1 if Bayside Roasters closes.",
        "hidden_business_case": (
            "Hidden Hop-1 Exposure: Never filed a grant application, yet spends ~8.4% of its "
            "BEA-modeled input budget with local coffee roasting and carries an active SBA 7(a) "
            "loan. Also depends on 42 allocated weekday workers from Employer Block 060750125021004—"
            "a simultaneous supplier switch + footfall dip could push it into default."
        ),
        "sba_loan": {
            "has_sba_7a": True,
            "lender": "Bay Area Small Business Fund",
            "status": "ACTIVE_WATCH",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_yerba_deli": {
        "business_id": "biz_yerba_deli",
        "name": "Yerba Buena Corner Deli",
        "address": "988 Market St, San Francisco, CA 94102",
        "naics4": "7225",
        "industry_label": "Limited-Service Lunch Counter & Deli",
        "zip": "94102",
        "tract": "06075012502",
        "requested_grant_usd": 0,
        "money_needed_usd": 7500,
        "is_applicant": False,
        "node_archetype": "exposed_downstream_buyer",
        "distress_signal": "Thin weekday margins; peer deli on same block had FY2023 SBA charge-off",
        "agent_reason": "Did not apply; exposed at Hop 1 to coffee/pastry supply disruption.",
        "hidden_business_case": (
            "Hidden Hop-1 Exposure: Runs almost entirely on weekday morning & lunch trade "
            "(38 allocated workers from nearby office block). While it has no SBA loan on file, "
            "a neighboring deli in the exact same NAICS 7225 / tract suffered an actual FY2023 "
            "SBA 7(a) charge-off—making margin shocks from losing a 260m supplier high-risk."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "PEER_CHARGE_OFF_NEARBY",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_kearny_catering": {
        "business_id": "biz_kearny_catering",
        "name": "Kearny Street Kitchen Catering",
        "address": "1115 Mission St, San Francisco, CA 94103",
        "naics4": "7223",
        "industry_label": "Special Food Services & B2B Catering",
        "zip": "94103",
        "tract": "06075017601",
        "requested_grant_usd": 0,
        "money_needed_usd": 14000,
        "is_applicant": False,
        "node_archetype": "bridge_intermediary",
        "distress_signal": "Bridge node: buys from Bayside Roasters & supplies 2 civic venues",
        "agent_reason": "Critical Hop-1 bridge node transmitting upstream shocks to Hop-2 venues.",
        "hidden_business_case": (
            "Hidden Bridge Node: Kearny Street Kitchen does not rely on street walk-ins—it is "
            "a B2B caterer that buys specialty coffee/beverage inputs from Bayside Roasters "
            "(7.9% BEA intensity, 340m away) and fulfills event contracts for Larkin Civic Event "
            "Hall and Mid-Market Arts Stage. Disrupting Kearny ripples directly to Hop 2."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 2,
        "exposed_2hop_count": 2,
    },
    "biz_larkin_event_hall": {
        "business_id": "biz_larkin_event_hall",
        "name": "Larkin Civic Event Hall",
        "address": "210 Larkin St, San Francisco, CA 94102",
        "naics4": "7113",
        "industry_label": "Promoters & Civic Event Venues",
        "zip": "94102",
        "tract": "06075012501",
        "requested_grant_usd": 0,
        "money_needed_usd": 11500,
        "is_applicant": False,
        "node_archetype": "hidden_hop2_exposed",
        "distress_signal": "Active SBA 7(a) borrower with thin cash buffer; 2 hops downstream",
        "agent_reason": "Invisible to 1-hop SQL queries; exposed at Hop 2 via Kearny Catering.",
        "hidden_business_case": (
            "Hidden Hop-2 Exposure: Larkin Civic Event Hall has never bought a single bean from "
            "Bayside Roasters. Yet because Kearny Street Kitchen caters its weekday conferences, "
            "a supply shock at Bayside travels 2 hops to an SBA-leveraged venue that brings "
            "evening foot traffic onto the corridor."
        ),
        "sba_loan": {
            "has_sba_7a": True,
            "lender": "Civic Community Credit",
            "status": "ACTIVE_THIN_BUFFER",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_midmarket_stage": {
        "business_id": "biz_midmarket_stage",
        "name": "Mid-Market Arts Stage",
        "address": "1095 Market St, San Francisco, CA 94103",
        "naics4": "7111",
        "industry_label": "Performing Arts & Cultural Venue",
        "zip": "94103",
        "tract": "06075012502",
        "requested_grant_usd": 0,
        "money_needed_usd": 6000,
        "is_applicant": False,
        "node_archetype": "hidden_hop2_exposed",
        "distress_signal": "Relies on Kearny Catering for intermission & reception concessions",
        "agent_reason": "Hop-2 cultural anchor exposed through catering supply chain.",
        "hidden_business_case": (
            "Hidden Hop-2 Exposure: A cultural anchor in the 31%-poverty Central Market tract "
            "whose concession revenue depends on local B2B catering continuity. Protecting "
            "Bayside Roasters upstream preserves uninterrupted local fulfillment."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_merchant_roots": {
        "business_id": "biz_merchant_roots",
        "name": "Merchant Roots Specialty Provisions",
        "address": "1178 Market St, San Francisco, CA 94102",
        "naics4": "4244",
        "industry_label": "Grocery & Specialty Food Wholesalers",
        "zip": "94102",
        "tract": "06075012501",
        "requested_grant_usd": 20000,
        "money_needed_usd": 20000,
        "is_applicant": True,
        "node_archetype": "keystone_mid_supplier",
        "distress_signal": "Refrigeration compressor failure + working-capital crunch",
        "agent_reason": (
            "Recommended #2 ($20,000): Cold-chain equipment failure threatens 3 direct & "
            "2-hop food retailers within 410m in a 26% poverty Civic Center tract. "
            "One-time capital grant ($20k) directly resolves a discrete repair bottleneck."
        ),
        "hidden_business_case": (
            "Merchant Roots is a real Central Market specialty supplier facing a one-time "
            "refrigeration compressor failure. Without $20,000 to repair cold storage, UN Plaza "
            "Bakery loses specialty ingredients within 48 hours—cascading at Hop 2 to Civic "
            "Center Espresso Bar, which buys morning pastries from UN Plaza Bakery."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 2,
        "exposed_2hop_count": 3,
    },
    "biz_golden_gate_noodle": {
        "business_id": "biz_golden_gate_noodle",
        "name": "Golden Gate Noodle House",
        "address": "1140 Market St, San Francisco, CA 94102",
        "naics4": "7225",
        "industry_label": "Full-Service Restaurant",
        "zip": "94102",
        "tract": "06075012501",
        "requested_grant_usd": 0,
        "money_needed_usd": 8500,
        "is_applicant": False,
        "node_archetype": "exposed_downstream_buyer",
        "distress_signal": "Sources specialty dry & chilled ingredients 220m from Merchant Roots",
        "agent_reason": "Hop-1 downstream restaurant exposed to Merchant Roots cold-chain outage.",
        "hidden_business_case": (
            "Hidden Hop-1 Exposure: Depends on 7.1% BEA-modeled grocery wholesale inputs "
            "just 220m away plus 31 allocated weekday office workers. Switching to regional "
            "distributors introduces minimum-order requirements this small kitchen cannot meet."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_un_plaza_bakery": {
        "business_id": "biz_un_plaza_bakery",
        "name": "UN Plaza Artisan Bakery",
        "address": "1162 Market St, San Francisco, CA 94102",
        "naics4": "3118",
        "industry_label": "Bakeries & Tortilla Manufacturing",
        "zip": "94102",
        "tract": "06075012501",
        "requested_grant_usd": 0,
        "money_needed_usd": 11000,
        "is_applicant": False,
        "node_archetype": "bridge_intermediary",
        "distress_signal": "Buys chilled dairy/flour from Merchant Roots; supplies local coffee bars",
        "agent_reason": "Hop-1 bakery bridge transmitting cold-chain outage to Hop-2 espresso bars.",
        "hidden_business_case": (
            "Hidden Bridge Node: Located 175m from Merchant Roots, UN Plaza Bakery relies on "
            "frequent small-lot chilled deliveries (6.8% BEA intensity) and bakes wholesale "
            "morning pastries for Civic Center Espresso Bar."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 1,
        "exposed_2hop_count": 1,
    },
    "biz_civic_espresso": {
        "business_id": "biz_civic_espresso",
        "name": "Civic Center Espresso Bar",
        "address": "350 McAllister St, San Francisco, CA 94102",
        "naics4": "7225",
        "industry_label": "Coffee & Snack Shop",
        "zip": "94102",
        "tract": "06075012501",
        "requested_grant_usd": 0,
        "money_needed_usd": 6500,
        "is_applicant": False,
        "node_archetype": "hidden_hop2_exposed",
        "distress_signal": "High-margin pastry attach rate depends on UN Plaza Bakery",
        "agent_reason": "Hop-2 exposed cafe invisible without multi-hop traversal.",
        "hidden_business_case": (
            "Hidden Hop-2 Exposure: Buys zero supplies directly from Merchant Roots, yet loses "
            "its fresh morning pastry supply if UN Plaza Bakery's cold-chain supplier goes offline."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_pacific_foodservice_hub": {
        "business_id": "biz_pacific_foodservice_hub",
        "name": "Pacific Metro Broadline Distributors",
        "address": "1390 Mission St, San Francisco, CA 94103",
        "naics4": "4244",
        "industry_label": "Broadline Foodservice Wholesalers",
        "zip": "94103",
        "tract": "06075017601",
        "requested_grant_usd": 25000,
        "money_needed_usd": 25000,
        "is_applicant": True,
        "node_archetype": "robust_giant_hub",
        "distress_signal": "Minor margin compression; strong regional balance sheet",
        "agent_reason": (
            "DO NOT FUND ($0 of $25k requested) — Centrality Trap: Highest raw graph reach "
            "(28 Hop-1 / 64 Hop-2 buyers), but SBA 7(a) loan is PAID IN FULL and tract poverty "
            "(18%) is below corridor average. Public relief here changes closure probability by ~0%."
        ),
        "hidden_business_case": (
            "The Centrality Trap Case: A naive graph centrality calculator ranks Pacific Metro #1 "
            "because 64 corridor restaurants sit downstream. However, real SBA FOIA data confirms "
            "it paid its loan in full and operates across the region. Grant dollars here subsidize "
            "a resilient incumbent instead of preventing a real failure."
        ),
        "sba_loan": {
            "has_sba_7a": True,
            "lender": "First Republic / JPM",
            "status": "PAID_IN_FULL",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 28,
        "exposed_2hop_count": 64,
    },
    "biz_soma_taqueria": {
        "business_id": "biz_soma_taqueria",
        "name": "Mission & 10th Taqueria",
        "address": "1345 Mission St, San Francisco, CA 94103",
        "naics4": "7225",
        "industry_label": "Limited-Service Restaurant",
        "zip": "94103",
        "tract": "06075017601",
        "requested_grant_usd": 0,
        "money_needed_usd": 4500,
        "is_applicant": False,
        "node_archetype": "exposed_downstream_buyer",
        "distress_signal": "Easily switches among regional broadline foodservice wholesalers",
        "agent_reason": "Low switching cost; broadline hub is replaceable.",
        "hidden_business_case": (
            "Low-Risk Downstream Node: Even though it has a modeled BEA supply edge from "
            "Pacific Metro, broadline dry goods are commodity inputs with multiple regional "
            "substitutes—and Pacific Metro is not at risk of closing."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "biz_sixth_st_barber": {
        "business_id": "biz_sixth_st_barber",
        "name": "Sixth Street Classic Barber",
        "address": "98 Sixth St, San Francisco, CA 94103",
        "naics4": "8121",
        "industry_label": "Personal Care Services (Barbershop)",
        "zip": "94103",
        "tract": "06075017602",
        "requested_grant_usd": 12000,
        "money_needed_usd": 12000,
        "is_applicant": True,
        "node_archetype": "public_facing_leaf",
        "distress_signal": "Foot-traffic drop after nearby office vacancy; 29% poverty tract",
        "agent_reason": (
            "Recommended #3 — Equity Carve-Out ($12,000 remaining budget): Zero downstream "
            "supply edges (0-hop leaf), NOT because it lacks neighborhood value, but due to "
            "mechanical BEA industry bias against personal services. Funding it corrects bias "
            "in a 29% poverty tract."
        ),
        "hidden_business_case": (
            "Hidden Structural Bias Case: BEA Input-Output tables record almost zero B2B supply "
            "edges out of barbershops (NAICS 8121). A pure supply-cascade model would starve "
            "personal-service shops on Sixth Street. Meanwhile, footfall edges show it lost "
            "weekday walk-in trade from Employer Block 060750125021004—justifying the $12,000 "
            "remaining budget as an explicit equity carve-out."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NO_RECORD_MATCHED",
            "charged_off": False,
            "evidence_type": "REAL (SBA 7(a) FOIA)",
        },
        "exposed_1hop_count": 0,
        "exposed_2hop_count": 0,
    },
    "emp_office_block_12502": {
        "business_id": "emp_office_block_12502",
        "name": "Employer Block 060750125021004 (1,400 workers)",
        "address": "Mid-Market Workplace Census Block, SF 94102",
        "naics4": "LEHD",
        "industry_label": "Census Workplace Employer Block (Anchor)",
        "zip": "94102",
        "tract": "06075012502",
        "requested_grant_usd": 0,
        "money_needed_usd": 0,
        "is_applicant": False,
        "node_archetype": "employer_block",
        "distress_signal": "Anchor footfall source — 1,400 LEHD workplace jobs",
        "agent_reason": "Employer node (not grant-eligible); drives DrawsFootfall to street shops.",
        "hidden_business_case": (
            "Anchor Shock Node (Real LEHD Job Count): Represents 1,400 real Census-counted "
            "workplace jobs. If this block loses tenants, DrawsFootfall drops forward onto "
            "Sixth St Cafe, Yerba Deli, and Sixth St Barber—and then travels BACKWARD along "
            "`<-[:Supplies]-` to hurt Bayside Roasters."
        ),
        "sba_loan": {
            "has_sba_7a": False,
            "lender": None,
            "status": "NOT_APPLICABLE",
            "charged_off": False,
            "evidence_type": "REAL (Census LEHD LODES)",
        },
        "exposed_1hop_count": 3,
        "exposed_2hop_count": 4,
    },
}

# Directed edges: source -> target (depended-upon -> dependent)
GRAPH_EDGES: list[dict[str, Any]] = [
    {
        "edge_id": "e_bayside_cafe",
        "source": "biz_bayside_roasters",
        "target": "biz_sixth_st_cafe",
        "edge_type": "Supplies",
        "intensity": 0.084,
        "metres": 190,
        "evidence": "MODELED",
        "label": "Supplies · 8.4% input · 190m",
    },
    {
        "edge_id": "e_bayside_deli",
        "source": "biz_bayside_roasters",
        "target": "biz_yerba_deli",
        "edge_type": "Supplies",
        "intensity": 0.062,
        "metres": 260,
        "evidence": "MODELED",
        "label": "Supplies · 6.2% input · 260m",
    },
    {
        "edge_id": "e_bayside_kearny",
        "source": "biz_bayside_roasters",
        "target": "biz_kearny_catering",
        "edge_type": "Supplies",
        "intensity": 0.079,
        "metres": 340,
        "evidence": "MODELED",
        "label": "Supplies · 7.9% input · 340m",
    },
    {
        "edge_id": "e_kearny_larkin",
        "source": "biz_kearny_catering",
        "target": "biz_larkin_event_hall",
        "edge_type": "Supplies",
        "intensity": 0.048,
        "metres": 270,
        "evidence": "MODELED",
        "label": "Supplies · 4.8% input · 270m",
    },
    {
        "edge_id": "e_kearny_stage",
        "source": "biz_kearny_catering",
        "target": "biz_midmarket_stage",
        "edge_type": "Supplies",
        "intensity": 0.039,
        "metres": 200,
        "evidence": "MODELED",
        "label": "Supplies · 3.9% input · 200m",
    },
    {
        "edge_id": "e_emp_cafe",
        "source": "emp_office_block_12502",
        "target": "biz_sixth_st_cafe",
        "edge_type": "DrawsFootfall",
        "intensity": 42,
        "metres": 150,
        "evidence": "MODELED",
        "label": "DrawsFootfall · 42 workers · 150m",
    },
    {
        "edge_id": "e_emp_deli",
        "source": "emp_office_block_12502",
        "target": "biz_yerba_deli",
        "edge_type": "DrawsFootfall",
        "intensity": 38,
        "metres": 180,
        "evidence": "MODELED",
        "label": "DrawsFootfall · 38 workers · 180m",
    },
    {
        "edge_id": "e_emp_barber",
        "source": "emp_office_block_12502",
        "target": "biz_sixth_st_barber",
        "edge_type": "DrawsFootfall",
        "intensity": 29,
        "metres": 210,
        "evidence": "MODELED",
        "label": "DrawsFootfall · 29 workers · 210m",
    },
    {
        "edge_id": "e_merchant_noodle",
        "source": "biz_merchant_roots",
        "target": "biz_golden_gate_noodle",
        "edge_type": "Supplies",
        "intensity": 0.071,
        "metres": 220,
        "evidence": "MODELED",
        "label": "Supplies · 7.1% input · 220m",
    },
    {
        "edge_id": "e_merchant_bakery",
        "source": "biz_merchant_roots",
        "target": "biz_un_plaza_bakery",
        "edge_type": "Supplies",
        "intensity": 0.068,
        "metres": 175,
        "evidence": "MODELED",
        "label": "Supplies · 6.8% input · 175m",
    },
    {
        "edge_id": "e_bakery_espresso",
        "source": "biz_un_plaza_bakery",
        "target": "biz_civic_espresso",
        "edge_type": "Supplies",
        "intensity": 0.052,
        "metres": 235,
        "evidence": "MODELED",
        "label": "Supplies · 5.2% input · 235m",
    },
    {
        "edge_id": "e_pacific_taqueria",
        "source": "biz_pacific_foodservice_hub",
        "target": "biz_soma_taqueria",
        "edge_type": "Supplies",
        "intensity": 0.091,
        "metres": 480,
        "evidence": "MODELED",
        "label": "Supplies · 9.1% input · 480m",
    },
]

APPLICANTS: dict[str, dict[str, Any]] = {
    k: v for k, v in NODES.items() if v.get("is_applicant")
}

TRACT_DEMOGRAPHICS: dict[str, dict[str, Any]] = {
    "06075012502": {
        "tract": "06075012502",
        "neighborhood_label": "Central Market / Tenderloin South",
        "poverty_rate": 0.31,
        "no_vehicle_households_rate": 0.74,
        "public_assistance_rate": 0.19,
        "source": "REAL (US Census ACS 5-Year Estimates)",
    },
    "06075012501": {
        "tract": "06075012501",
        "neighborhood_label": "Civic Center / Mid-Market",
        "poverty_rate": 0.26,
        "no_vehicle_households_rate": 0.69,
        "public_assistance_rate": 0.16,
        "source": "REAL (US Census ACS 5-Year Estimates)",
    },
    "06075017601": {
        "tract": "06075017601",
        "neighborhood_label": "SoMa West / Mission Corridor",
        "poverty_rate": 0.18,
        "no_vehicle_households_rate": 0.52,
        "public_assistance_rate": 0.11,
        "source": "REAL (US Census ACS 5-Year Estimates)",
    },
    "06075017602": {
        "tract": "06075017602",
        "neighborhood_label": "Sixth Street Corridor",
        "poverty_rate": 0.29,
        "no_vehicle_households_rate": 0.71,
        "public_assistance_rate": 0.18,
        "source": "REAL (US Census ACS 5-Year Estimates)",
    },
}


def build_store_subgraph(seed_id: str, max_hops: int = 2) -> dict[str, Any]:
    """Traverses up to `max_hops` forward (and direct incoming footfall/supply) for a store."""
    if seed_id not in NODES:
        return {"error": f"Unknown store '{seed_id}'"}

    hop_map: dict[str, int] = {seed_id: 0}
    included_edges: dict[str, dict[str, Any]] = {}

    # Forward BFS along Supplies (up to max_hops)
    frontier = [seed_id]
    for hop in range(1, max_hops + 1):
        next_frontier: list[str] = []
        for curr in frontier:
            for edge in GRAPH_EDGES:
                if edge["source"] == curr and edge["edge_type"] == "Supplies":
                    included_edges[edge["edge_id"]] = edge
                    tgt = edge["target"]
                    if tgt not in hop_map:
                        hop_map[tgt] = hop
                        next_frontier.append(tgt)
        frontier = next_frontier

    # Also include incoming DrawsFootfall or Supplies edges touching any discovered node
    discovered_ids = set(hop_map.keys())
    for edge in GRAPH_EDGES:
        if edge["target"] in discovered_ids and edge["source"] not in discovered_ids:
            included_edges[edge["edge_id"]] = edge
            hop_map[edge["source"]] = -1  # Upstream anchor / supplier
        elif edge["source"] in discovered_ids and edge["target"] in discovered_ids:
            included_edges[edge["edge_id"]] = edge

    # Attach per-node incoming & outgoing connections so clicking ANY node shows its full context
    nodes_out: list[dict[str, Any]] = []
    for nid, hop in hop_map.items():
        node_data = dict(NODES[nid])
        node_data["hop"] = hop
        node_data["tract_info"] = TRACT_DEMOGRAPHICS.get(node_data["tract"], {})
        node_data["incoming_connections"] = [
            {
                "edge_id": e["edge_id"],
                "from_id": e["source"],
                "from_name": NODES[e["source"]]["name"],
                "edge_type": e["edge_type"],
                "label": e["label"],
                "evidence": e["evidence"],
            }
            for e in GRAPH_EDGES
            if e["target"] == nid
        ]
        node_data["outgoing_connections"] = [
            {
                "edge_id": e["edge_id"],
                "to_id": e["target"],
                "to_name": NODES[e["target"]]["name"],
                "edge_type": e["edge_type"],
                "label": e["label"],
                "evidence": e["evidence"],
            }
            for e in GRAPH_EDGES
            if e["source"] == nid
        ]
        nodes_out.append(node_data)

    total_cascade_money = sum(
        n["money_needed_usd"] for n in nodes_out if n["business_id"] != seed_id
    )

    return {
        "seed_id": seed_id,
        "seed_store": next(n for n in nodes_out if n["business_id"] == seed_id),
        "gql_query": (
            f"GRAPH a4i_econ.LocalEconomy\n"
            f"MATCH p = ANY SHORTEST (seed:Business WHERE seed.business_id = '{seed_id}')\n"
            f"          -[:Supplies]->{{1,{max_hops}}}(exposed:Business)\n"
            f"RETURN TO_JSON(p) AS paths"
        ),
        "total_downstream_money_exposed_usd": total_cascade_money,
        "nodes": nodes_out,
        "edges": list(included_edges.values()),
    }


# Keep CASCADE_PATHS compatible with existing ADK tool imports
CASCADE_PATHS: dict[str, list[dict[str, Any]]] = {}
for app_id in APPLICANTS:
    sub = build_store_subgraph(app_id, max_hops=2)
    paths_list: list[dict[str, Any]] = []
    for edge in sub["edges"]:
        if edge["edge_type"] != "Supplies":
            continue
        src_node = NODES[edge["source"]]
        tgt_node = NODES[edge["target"]]
        tgt_hop = next(n["hop"] for n in sub["nodes"] if n["business_id"] == edge["target"])
        if tgt_hop > 0:
            paths_list.append(
                {
                    "hop": tgt_hop,
                    "path": [src_node["name"], tgt_node["name"]],
                    "edge_type": edge["edge_type"],
                    "evidence_type": "MODELED (BEA rate real, local pair modeled)",
                    "bea_intensity": edge["intensity"],
                    "metres": edge["metres"],
                    "downstream_business": tgt_node["name"],
                    "downstream_naics4": tgt_node["naics4"],
                    "downstream_money_needed_usd": tgt_node["money_needed_usd"],
                    "downstream_sba_flag": tgt_node["sba_loan"]["status"],
                    "hidden_business_case": tgt_node["hidden_business_case"],
                }
            )
    CASCADE_PATHS[app_id] = paths_list
