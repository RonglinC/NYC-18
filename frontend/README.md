# Front End — ADK Web Starter (`frontend/`)

This folder scaffolds the **Front End lane** on top of **Google ADK (`adk web`)** with realistic mocked **Central Market** graph tools (`a4i_econ` schema) so the UI and demo flow work immediately—without waiting on the Data or Agent lanes.

## Directory Structure

```text
frontend/
├── README.md                  # Setup, sample prompts, and swap-to-live guide
├── requirements.txt           # google-adk, FastAPI, BigQuery dependencies
├── .env.example               # Environment template for Vertex AI or Gemini API key
├── server.py                  # Cloud Run / custom UI FastAPI wrapper (`get_fast_api_app`)
└── grant_advisor/             # ADK Web agent package
    ├── __init__.py            # Exports `agent` module for ADK discovery
    ├── agent.py               # `root_agent` + 4 Grant Officer tools
    └── mock_data.py           # Central Market mock nodes, 2-hop cascades, SBA & ACS data
```

## Quick Start (Cloud Shell or Local)

1. **Install dependencies:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r frontend/requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp frontend/.env.example frontend/grant_advisor/.env
   # Edit frontend/grant_advisor/.env with your GOOGLE_CLOUD_PROJECT (or GOOGLE_API_KEY)
   ```

3. **Launch `adk web`:**
   From the repository root:
   ```bash
   adk web frontend --port 8080
   ```
   *(Or `cd frontend && adk web --port 8080`)*

   Open `http://localhost:8080` (or use Cloud Shell **Web Preview → Preview on port 8080**) and select **`grant_advisor`** in the top-left agent dropdown.

## Demo Prompts to Test Immediately

Try the 7 Grant Officer questions from the challenge brief:
1. *"We have $50,000 for Central Market. List our applicants and tell me whose closure causes the worst multi-hop damage—without falling for the centrality trap."*
2. *"Show me the exact 2-hop GQL cascade paths for Bayside Roasters vs. Merchant Roots, and tell me if any downstream buyers are already fragile."*
3. *"Run an equity and BEA industry-bias audit if we fund Bayside Roasters and Sixth Street Classic Barber."*
4. *"Is Bayside Roasters behind on rent, and what does an $18,000 grant actually change?"*
5. *"Write up the Friday Grant Memo for the OEWD Director."*

## Swapping Mock Data for the Live Agent

When the Agent & Data lanes finish `agent/` and BigQuery `a4i_econ.LocalEconomy`:
- Point `adk web` at the root or replace the tool bodies in `grant_advisor/agent.py` with the live BigQuery GQL / MCP Toolbox calls.
- Or extend `frontend/server.py` to serve a custom **Grant Officer Decision Desk UI** backed by ADK's `/run_sse` endpoint.
