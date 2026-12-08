"""ADK Web + Mission Street Track 3 (Anchor Closure) 2-View HITL Dashboard server.

Run from the repository root:
    python frontend/server.py

Serves:
  - `/`           -> 2-View HITL Grant Officer Dashboard (Mission St · Track 3)
  - `/dev-ui/`    -> Built-in Google ADK Web debugger UI
  - `/api/stores` -> Layer 1–3 weighted ranking & $50k allocation (accepts HITL weights)
  - `/api/stores/{store_id}` -> Store detail + Track 3 bidirectional graph + per-node hidden cases
  - `/api/memo`   -> Shared Agent <-> UI Grant Memo JSON contract
  - `/api/agent/ask` -> Live ADK `grant_advisor` agent query (with grounded fallback)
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
    DEFAULT_WEIGHTS,
    NODES,
    build_grant_memo_contract,
    build_store_subgraph,
    score_and_allocate_stores,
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
    app.router.routes = [
        r for r in app.router.routes if getattr(r, "path", None) != "/"
    ]
except Exception:
    app = FastAPI(title="Mission Street Anchor-Closure Grant Advisor (Track 3)")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class AgentQuestionRequest(BaseModel):
    store_id: str
    question: str
    weights: dict[str, Any] | None = None


@app.get("/")
def serve_dashboard() -> FileResponse:
    """Serves the 2-View Mission Street Track 3 HITL Dashboard."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/stores")
def get_stores(
    w_footfall: float = DEFAULT_WEIGHTS["w_footfall"],
    w_supply: float = DEFAULT_WEIGHTS["w_supply"],
    w_sba: float = DEFAULT_WEIGHTS["w_sba"],
    w_equity: float = DEFAULT_WEIGHTS["w_equity"],
    equity_carveout: bool = DEFAULT_WEIGHTS["equity_carveout"],
) -> dict[str, Any]:
    """View 1 API: Re-runs Layer 1–3 scoring & budget allocation under live HITL weights."""
    result = score_and_allocate_stores(
        w_footfall=w_footfall,
        w_supply=w_supply,
        w_sba=w_sba,
        w_equity=w_equity,
        equity_carveout=equity_carveout,
    )
    result["adk_web_available"] = ADK_AVAILABLE
    return result


@app.get("/api/stores/{store_id}")
def get_store_detail(store_id: str, max_hops: int = 2) -> JSONResponse:
    """View 2 API: Returns Track 3 bidirectional graph + per-node hidden cases & connections."""
    subgraph = build_store_subgraph(store_id, max_hops=max_hops)
    if "error" in subgraph:
        return JSONResponse(status_code=404, content=subgraph)
    return JSONResponse(content=subgraph)


@app.get("/api/memo")
def get_grant_memo(
    primary: str = "biz_la_palma_tortilleria",
    runner_up: str = "biz_el_farolito_lunch",
    w_footfall: float = DEFAULT_WEIGHTS["w_footfall"],
    w_supply: float = DEFAULT_WEIGHTS["w_supply"],
    w_sba: float = DEFAULT_WEIGHTS["w_sba"],
    w_equity: float = DEFAULT_WEIGHTS["w_equity"],
    equity_carveout: bool = DEFAULT_WEIGHTS["equity_carveout"],
) -> dict[str, Any]:
    """Returns the shared Agent <-> UI Grant Memo JSON contract under current HITL weights."""
    return build_grant_memo_contract(
        primary_store_id=primary,
        runner_up_store_id=runner_up,
        weights={
            "w_footfall": w_footfall,
            "w_supply": w_supply,
            "w_sba": w_sba,
            "w_equity": w_equity,
            "equity_carveout": equity_carveout,
        },
    )


@app.post("/api/agent/ask")
async def ask_agent(payload: AgentQuestionRequest) -> dict[str, Any]:
    """Queries live ADK `grant_advisor` if credentials exist, else returns grounded Track 3 analysis."""
    node = NODES.get(payload.store_id)
    if not node:
        return {"mode": "error", "answer": f"Unknown store_id '{payload.store_id}'."}

    weights = payload.weights or DEFAULT_WEIGHTS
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
                f"Mission Street Track 3 (Anchor Closure). Current HITL weights: {weights}. "
                f"Focus node: `{node['name']}` (business_id='{node['business_id']}'). "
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
                return {"mode": "Live ADK + Gemini (Track 3)", "answer": "\n".join(reply_parts)}
        except Exception as exc:
            fallback_note = f"(Live ADK call fell back to structured Track 3 analysis: {exc})\n\n"
        else:
            fallback_note = ""
    else:
        fallback_note = ""

    sub = build_store_subgraph(node["business_id"], max_hops=2)
    connected = [n["name"] for n in sub["nodes"] if n["business_id"] != node["business_id"]]
    conn_text = ", ".join(connected) if connected else "None (0-edge leaf)"

    answer = (
        f"{fallback_note}"
        f"Mission Street · Track 3 Anchor Closure Analysis\n"
        f"Store: {node['name']} (NAICS {node['naics4']} · {node['industry_label']})\n"
        f"Money Needed / Buffer: ${node['money_needed_usd']:,}\n"
        f"SBA 7(a) Status (REAL FOIA): {node['sba_loan']['status']}\n"
        f"Active HITL Weights: Footfall={weights.get('w_footfall')}, Supply={weights.get('w_supply')}, "
        f"SBA={weights.get('w_sba')}, Equity={weights.get('w_equity')}, "
        f"Equity Carve-Out={weights.get('equity_carveout')}\n\n"
        f"Hidden Business Case:\n{node['hidden_business_case']}\n\n"
        f"Connected Track 3 Nodes ({len(connected)}): {conn_text}\n\n"
        f"Provenance: SF Registry, LEHD 1,650 anchor jobs, ACS 20-tract poverty, and SBA 7(a) loans "
        f"are REAL; distance-decayed DrawsFootfall & backward `<-[:Supplies]-` pairings are MODELED."
    )
    return {"mode": "ADK Grounded Track 3 Mode", "answer": answer}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
