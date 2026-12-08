"""ADK Web + Custom 2-View Grant Officer Dashboard server.

Run from the repository root:
    python frontend/server.py

Serves:
  - `/`           -> 2-View Grant Officer Dashboard (Store Table + Supply Cascade Graph)
  - `/dev-ui/`    -> Built-in Google ADK Web debugger UI
  - `/api/stores` -> Corridor applicants table with agent reasoning
  - `/api/stores/{store_id}` -> Store detail + 2-hop supply graph + per-node hidden cases
  - `/api/agent/ask` -> Live ADK `grant_advisor` agent query (with structured fallback)
"""

import os
import sys
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

FRONTEND_DIR = Path(__file__).resolve().parent
STATIC_DIR = FRONTEND_DIR / "static"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from grant_advisor.mock_data import (  # noqa: E402
    APPLICANTS,
    NODES,
    SCENARIO_SUMMARY,
    build_store_subgraph,
)

# Mount Google ADK Web FastAPI app (keeps `/dev-ui/` and ADK REST routes active)
ADK_AVAILABLE = False
try:
    from google.adk.cli.fast_api import get_fast_api_app

    app = get_fast_api_app(
        agents_dir=str(FRONTEND_DIR),
        web=True,
    )
    ADK_AVAILABLE = True
    # Remove ADK's default `/` redirect so `/` renders our custom 2-view dashboard,
    # while `/dev-ui/` remains accessible via the top-right button.
    app.router.routes = [
        r for r in app.router.routes if getattr(r, "path", None) != "/"
    ]
except Exception:
    app = FastAPI(title="Corridor Resilience Grant Advisor Dashboard")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class AgentQuestionRequest(BaseModel):
    store_id: str
    question: str


@app.get("/")
def serve_dashboard() -> FileResponse:
    """Serves the 2-View Grant Officer Dashboard."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/stores")
def get_stores() -> dict[str, Any]:
    """View 1 API: Returns corridor scenario and grant applicant stores with agent reasoning."""
    return {
        "scenario": SCENARIO_SUMMARY,
        "adk_web_available": ADK_AVAILABLE,
        "stores": list(APPLICANTS.values()),
    }


@app.get("/api/stores/{store_id}")
def get_store_detail(store_id: str, max_hops: int = 2) -> JSONResponse:
    """View 2 API: Returns store details, supply graph nodes/edges, and per-node hidden cases."""
    subgraph = build_store_subgraph(store_id, max_hops=max_hops)
    if "error" in subgraph:
        return JSONResponse(status_code=404, content=subgraph)
    return JSONResponse(content=subgraph)


@app.post("/api/agent/ask")
async def ask_agent(payload: AgentQuestionRequest) -> dict[str, Any]:
    """Queries the live ADK `grant_advisor` agent if credentials are set, else returns grounded tool analysis."""
    node = NODES.get(payload.store_id)
    if not node:
        return {"mode": "error", "answer": f"Unknown store_id '{payload.store_id}'."}

    has_creds = bool(
        os.getenv("GOOGLE_API_KEY")
        or (
            os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() == "true"
            and os.getenv("GOOGLE_CLOUD_PROJECT")
        )
    )

    if ADK_AVAILABLE and has_creds:
        try:
            from google.adk.runners import InMemoryRunner
            from google.genai import types
            from grant_advisor.agent import root_agent

            runner = InMemoryRunner(agent=root_agent, app_name="grant_advisor")
            session = await runner.session_service.create_session(
                app_name="grant_advisor", user_id="grant_officer"
            )
            prompt = (
                f"Focus on store `{node['name']}` (business_id='{node['business_id']}'). "
                f"Officer question: {payload.question}"
            )
            content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            reply_parts: list[str] = []
            async for event in runner.run_async(
                user_id="grant_officer", session_id=session.id, new_message=content
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            reply_parts.append(part.text)
            if reply_parts:
                return {"mode": "Live ADK + Gemini", "answer": "\n".join(reply_parts)}
        except Exception as exc:
            # Fall back smoothly during demos if GCP auth or quota fails
            fallback_note = f"(Live ADK call fell back to structured analysis: {exc})\n\n"
        else:
            fallback_note = ""
    else:
        fallback_note = ""

    # Grounded structured fallback using the exact same ADK graph tools & data
    sub = build_store_subgraph(node["business_id"], max_hops=2)
    downstream_names = [
        n["name"] for n in sub["nodes"] if n["business_id"] != node["business_id"]
    ]
    downstream_summary = (
        ", ".join(downstream_names) if downstream_names else "None (0-hop leaf node)"
    )

    answer = (
        f"{fallback_note}"
        f"Store: {node['name']} (NAICS {node['naics4']} · {node['industry_label']})\n"
        f"Money Needed / Buffer: ${node['money_needed_usd']:,}\n"
        f"SBA 7(a) Status (REAL FOIA): {node['sba_loan']['status']}\n\n"
        f"Agent Recommendation:\n{node['agent_reason']}\n\n"
        f"Hidden Business Case:\n{node['hidden_business_case']}\n\n"
        f"Connected Corridor Nodes ({len(downstream_names)}): {downstream_summary}\n\n"
        f"Data Provenance: Business locations, ACS tract poverty, and SBA 7(a) loan records "
        f"are REAL government data; Supplies and DrawsFootfall edges are MODELED from federal "
        f"BEA purchase intensities and LEHD block job counts."
    )
    return {"mode": "ADK Grounded Tool Mode", "answer": answer}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
