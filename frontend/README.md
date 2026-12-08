# Front End — ADK Web + 2-View Grant Officer Dashboard (`frontend/`)

This folder pairs **Google ADK (`get_fast_api_app` / `adk web`)** with a custom **2-View Grant Officer Dashboard** built for San Francisco's **Central Market** corridor:

1. **View 1 — Grant Applicant Stores Table (`/`)**: Lists each store's **Store Name**, **Industry (NAICS)**, **Money Needed ($)**, and **ADK Agent Reasoning** for why the store needs (or should not receive) relief money.
2. **View 2 — Store Detail & Interactive Supply Cascade Graph**: Click any store in the table to inspect its **Hidden Business Case** and interactive **Supply & Footfall Graph**. Every node displays the **Store Name** and **Money Needed ($)**, and clicking **any node** updates the side inspector with that node's own **Hidden Business Case** and **Incoming / Outgoing Connections**.
3. **Built-in ADK Web Debugger (`/dev-ui/`)**: Still accessible anytime via the top-right **"Open ADK Web Debugger ↗"** button.

## Quick Start (Cloud Shell or Local)

```bash
cd ~/Projects/NYC-18
git pull origin frontend

python3 -m venv .venv
source .venv/bin/activate
pip install -r frontend/requirements.txt

# Launch BOTH the 2-View Dashboard (/) and ADK Web (/dev-ui/) on 0.0.0.0:8080
python frontend/server.py
```

In Google Cloud Shell, click **Web Preview → Preview on port 8080**.

> **Optional (Live Gemini Reasoning):** Copy `frontend/.env.example` to `frontend/grant_advisor/.env` and set `GOOGLE_CLOUD_PROJECT` (for Vertex AI) or `GOOGLE_API_KEY`. Even without credentials, the dashboard runs seamlessly in grounded tool mode.
