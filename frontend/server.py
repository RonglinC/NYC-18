"""FastAPI + Google ADK Web server for NYC-18 Track 3 ("Supply-Chain Social Security").

Run from repository root:
    python frontend/server.py
or:
    uvicorn frontend.server:app --host 0.0.0.0 --port 8080

Serves:
  - `/`                           -> Civic Editorial 2-View Dashboard (Mission St · Track 3)
  - `/dev-ui/`                    -> Built-in Google ADK Web debugger (4-agent hierarchy + BQ MCP)
  - `GET  /api/health`            -> Project, LocalEconomy L1 schema, and cache readiness
  - `GET  /api/cache/status`      -> Live 3-Tier Cache (L1/L2/L3) hit/miss telemetry
  - `POST /api/cache/clear`       -> Clears in-memory L1/L2/L3 cache
  - `GET  /api/mcp/probe`         -> Live connectivity check to https://bigquery.googleapis.com/mcp
  - `GET  /api/stores`            -> View 1: 90-day closing Main Stores (LocalEconomy GQL + L2 cache)
  - `GET  /api/stores/{store_id}` -> View 2: Deep backward GQL + dotted sibling stores + $150k split
  - `POST /api/stores/{store_id}/allocate` -> <2ms live slider recalculation over L2 cache
  - `GET  /api/memo`              -> L3-cached 7-part Friday City Council Grant Memo
  - `POST /api/agent/ask`         -> Live ADK CouncilBriefingCoordinator (with grounded fallback)
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sys
import threading
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

FRONTEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_DIR.parent
STATIC_DIR = FRONTEND_DIR / "static"

for p in (str(REPO_ROOT), str(FRONTEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent.mcp_bigquery import probe_bigquery_mcp  # noqa: E402
from agent.prompts import list_prompt_files  # noqa: E402
from agent.tools import generate_council_grant_memo  # noqa: E402
from backend.cache import GLOBAL_CACHE  # noqa: E402
from backend.gcp_auth import DEFAULT_BUDGET_USD, DEFAULT_DATASET, DEFAULT_GRAPH, get_project_id  # noqa: E402
from backend.gql_service import (  # noqa: E402
    fetch_local_economy_schema,
    get_90day_closing_stores,
    get_store_deep_cascade,
)

# Mount Google ADK Web FastAPI app so `/dev-ui/` exposes our 4-agent system & MCP traces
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
    app = FastAPI(title="NYC-18 Supply-Chain Social Security (Track 3)")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _warmup_caches_async() -> None:
    """Warms L1 LocalEconomy schema cache in background without blocking Cloud Run startup."""
    try:
        fetch_local_economy_schema(force_refresh=False)
    except Exception:
        pass


@app.on_event("startup")
def on_startup() -> None:
    threading.Thread(target=_warmup_caches_async, daemon=True).start()


class AllocateRequest(BaseModel):
    budget_usd: float = Field(default=DEFAULT_BUDGET_USD, ge=0, le=5_000_000)
    weights: dict[str, Any] | None = None
    max_hops: int = Field(default=5, ge=1, le=5)


class AgentAskRequest(BaseModel):
    store_id: str
    question: str
    budget_usd: float = Field(default=DEFAULT_BUDGET_USD, ge=0, le=5_000_000)
    weights: dict[str, Any] | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


AUTH_SECRET = os.getenv("SESSION_SECRET", "mission-st-oe-wd-secure-secret-2026")
DEMO_USERS: dict[str, str] = {
    "officer@sf.gov": "mission2026",
    "officer": "mission2026",
    "admin": "mission2026",
}


def _create_session_token(username: str) -> str:
    sig = hmac.new(AUTH_SECRET.encode(), username.encode(), hashlib.sha256).hexdigest()
    return f"{username}:{sig}"


def _verify_session_token(token: str | None) -> str | None:
    if not token or ":" not in token:
        return None
    username, sig = token.split(":", 1)
    expected = hmac.new(AUTH_SECRET.encode(), username.encode(), hashlib.sha256).hexdigest()
    if hmac.compare_digest(sig, expected):
        return username
    return None


@app.get("/login")
def serve_login(request: Request) -> Response:
    if _verify_session_token(request.cookies.get("session_id")):
        return RedirectResponse(url="/", status_code=303)
    return FileResponse(str(STATIC_DIR / "login.html"))


@app.post("/api/login")
def api_login(payload: LoginRequest, response: Response) -> JSONResponse:
    user = payload.username.strip().lower()
    pwd = payload.password.strip()
    if user in DEMO_USERS and DEMO_USERS[user] == pwd:
        token = _create_session_token(user)
        res = JSONResponse(content={"status": "ok", "user": user, "redirect": "/"})
        res.set_cookie(
            key="session_id",
            value=token,
            max_age=86400,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return res
    return JSONResponse(status_code=401, content={"detail": "Invalid officer email or password."})


@app.get("/logout")
def logout() -> RedirectResponse:
    res = RedirectResponse(url="/login", status_code=303)
    res.delete_cookie(key="session_id", path="/")
    return res


@app.post("/api/logout")
def api_logout() -> JSONResponse:
    res = JSONResponse(content={"status": "logged_out"})
    res.delete_cookie(key="session_id", path="/")
    return res


@app.get("/api/me")
def get_current_user(request: Request) -> dict[str, Any]:
    user = _verify_session_token(request.cookies.get("session_id"))
    return {"authenticated": bool(user), "user": user}


@app.get("/")
def serve_dashboard(request: Request) -> Response:
    user = _verify_session_token(request.cookies.get("session_id"))
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    schema = fetch_local_economy_schema(force_refresh=False)
    return {
        "status": "ok",
        "project_id": get_project_id(),
        "dataset": DEFAULT_DATASET,
        "graph": f"{DEFAULT_DATASET}.{DEFAULT_GRAPH}",
        "default_budget_usd": DEFAULT_BUDGET_USD,
        "adk_web_available": ADK_AVAILABLE,
        "l1_schema_status": schema.get("cache_status"),
        "business_properties_count": len(schema.get("business_properties") or []),
        "agent_prompts": list_prompt_files(),
        "cache": GLOBAL_CACHE.status(),
    }


@app.get("/api/cache/status")
def cache_status() -> dict[str, Any]:
    return GLOBAL_CACHE.status()


@app.post("/api/cache/clear")
def cache_clear() -> dict[str, Any]:
    GLOBAL_CACHE.clear_memory()
    return {"cleared": True, "cache": GLOBAL_CACHE.status()}


@app.get("/api/mcp/probe")
async def mcp_probe() -> dict[str, Any]:
    return await probe_bigquery_mcp()


@app.get("/api/stores")
def list_closing_stores(
    response: Response,
    budget_usd: float = Query(default=DEFAULT_BUDGET_USD, ge=0, le=5_000_000),
    limit: int = Query(default=12, ge=1, le=30),
    force_refresh: bool = Query(default=False),
) -> JSONResponse:
    """View 1 API: Lists 90-day closing Mission Street stores from `LocalEconomy` GQL (L2 cached)."""
    try:
        data = get_90day_closing_stores(
            limit=limit,
            budget_usd=budget_usd,
            force_refresh=force_refresh,
        )
        data["adk_web_available"] = ADK_AVAILABLE
        response.headers["X-Cache-Status"] = str(data.get("cache_status", "UNKNOWN"))
        response.headers["X-Latency-Ms"] = str(data.get("latency_ms", 0))
        return JSONResponse(content=data, headers=dict(response.headers))
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})


@app.get("/api/stores/{store_id}")
def get_store_detail(
    store_id: str,
    response: Response,
    max_hops: int = Query(default=5, ge=1, le=5),
    budget_usd: float = Query(default=DEFAULT_BUDGET_USD, ge=0, le=5_000_000),
    force_refresh: bool = Query(default=False),
) -> JSONResponse:
    """View 2 API: Deep backward GQL (`<-[:Supplies]-`) + dotted sibling stores + $150k split."""
    try:
        data = get_store_deep_cascade(
            store_id=store_id,
            max_hops=max_hops,
            budget_usd=budget_usd,
            force_refresh=force_refresh,
        )
        if "error" in data:
            return JSONResponse(status_code=404, content=data)
        headers = {
            "X-Cache-Status": str(data.get("cache_status", "UNKNOWN")),
            "X-Latency-Ms": str(data.get("latency_ms", 0)),
        }
        return JSONResponse(content=data, headers=headers)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})


@app.post("/api/stores/{store_id}/allocate")
def allocate_for_store(store_id: str, payload: AllocateRequest) -> JSONResponse:
    """Pure-Python (<2ms) 4-factor budget recalculation over L2-cached `LocalEconomy` subgraph."""
    try:
        data = get_store_deep_cascade(
            store_id=store_id,
            max_hops=payload.max_hops,
            budget_usd=payload.budget_usd,
            weights=payload.weights,
            force_refresh=False,
        )
        if "error" in data:
            return JSONResponse(status_code=404, content=data)
        return JSONResponse(
            content=data,
            headers={
                "X-Cache-Status": str(data.get("cache_status", "UNKNOWN")),
                "X-Latency-Ms": str(data.get("latency_ms", 0)),
            },
        )
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})


@app.get("/api/memo")
def get_grant_memo(
    store_id: str = Query(..., description="Closing store business_id"),
    budget_usd: float = Query(default=DEFAULT_BUDGET_USD, ge=0, le=5_000_000),
    w_stores: float = Query(default=30.0),
    w_jobs: float = Query(default=30.0),
    w_demo: float = Query(default=25.0),
    w_rev: float = Query(default=15.0),
    must_have_mult: float = Query(default=1.75),
    log_to_audit: bool = Query(default=False),
    force_refresh: bool = Query(default=False),
) -> JSONResponse:
    """Returns L3-cached 7-part Friday City Council Grant Memo."""
    memo = generate_council_grant_memo(
        store_id=store_id,
        budget_usd=budget_usd,
        w_stores=w_stores,
        w_jobs=w_jobs,
        w_demo=w_demo,
        w_rev=w_rev,
        must_have_mult=must_have_mult,
        log_to_audit=log_to_audit,
        force_refresh=force_refresh,
    )
    if "error" in memo:
        return JSONResponse(status_code=404, content=memo)
    return JSONResponse(
        content=memo,
        headers={
            "X-Cache-Status": str(memo.get("cache_status", "UNKNOWN")),
            "X-Latency-Ms": str(memo.get("latency_ms", 0)),
        },
    )


def _grounded_tool_answer(cascade: dict[str, Any], question: str) -> dict[str, Any]:
    """Deterministic grounded fallback using live `LocalEconomy` GQL data."""
    store = cascade["store"]
    suppliers = store["suppliers"]
    alloc = cascade["allocation"]
    ql = question.lower()
    funded = [s for s in suppliers if float(s.get("payout") or 0) > 0]
    lead = funded[0] if funded else (suppliers[0] if suppliers else None)
    runner = funded[1] if len(funded) > 1 else lead
    cites: list[dict[str, str]] = []

    if "chain" in ql or "hub" in ql:
        chains = alloc.get("excluded_chains") or []
        if chains:
            names = ", ".join(c["name"] for c in chains)
            ans = (
                f"Multi-location corporate chains ({names}) are explicitly excluded ($0 payout) "
                f"to defeat the centrality trap and reserve the ${alloc['budget_usd']:,.0f} pool "
                f"for independent local suppliers."
            )
        else:
            ans = (
                f"No multi-location chains appear in {store['name']}'s upstream cascade; "
                f"all {len(funded)} funded suppliers are independent local businesses."
            )
    elif "race" in ql or "equity" in ql or "acs" in ql or "demo" in ql:
        eq = alloc["equity_audit"]
        ans = (
            f"Zero race or ethnicity columns exist in our schema or scoring inputs. "
            f"Funded tracts average {eq['avg_funded_poverty_rate']*100:.1f}% poverty ({eq['verdict']}). "
            f"{eq['bea_bias_note']}"
        )
    elif "dotted" in ql or "sibling" in ql or "other store" in ql:
        if lead:
            sibs = ", ".join(lead["siblings"][:5]) or "none"
            ans = (
                f"Stabilizing {lead['name']} (${lead['payout']:,.0f}) protects "
                f"{lead['siblingsCount']} dotted-line active corridor stores that buy from it: {sibs}."
            )
            cites = [{"id": lead["id"], "name": lead["name"]}]
        else:
            ans = "No dotted sibling stores found for this supplier chain."
    else:
        if lead:
            ans = (
                f"From GRAPH a4i_econ.LocalEconomy ({cascade['cache_status']}), closing {store['name']} "
                f"ripples {cascade['max_hops_reached']} hops upstream across {len(suppliers)} suppliers. "
                f"Under the ${alloc['budget_usd']:,.0f} pool, {lead['name']} leads with "
                f"${lead['payout']:,.0f} (Hop {lead['hop']}, {lead['tier']}, {lead['jobsRisk']} jobs at risk, "
                f"{lead['siblingsCount']} dotted stores), followed by {runner['name']} "
                f"(${runner['payout']:,.0f}). Total allocated: ${alloc['allocated_usd']:,.0f}."
            )
            cites = [{"id": lead["id"], "name": lead["name"]}]
            if runner and runner["id"] != lead["id"]:
                cites.append({"id": runner["id"], "name": runner["name"]})
        else:
            ans = f"No upstream supply-chain businesses found for {store['name']}."

    return {
        "mode": f"Grounded LocalEconomy GQL ({cascade['cache_status']})",
        "answer": ans,
        "cites": cites,
        "cache_status": cascade["cache_status"],
    }


@app.post("/api/agent/ask")
async def ask_agent(payload: AgentAskRequest) -> JSONResponse:
    """Queries live 4-agent ADK `CouncilBriefingCoordinator` with grounded fallback."""
    cascade = get_store_deep_cascade(
        store_id=payload.store_id,
        max_hops=5,
        budget_usd=payload.budget_usd,
        weights=payload.weights,
    )
    if "error" in cascade:
        return JSONResponse(status_code=404, content=cascade)

    has_model_creds = bool(
        os.getenv("GOOGLE_API_KEY")
        or (
            os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() == "true"
            and os.getenv("GOOGLE_CLOUD_PROJECT")
        )
    )

    if ADK_AVAILABLE and has_model_creds:
        try:
            from google.adk.runners import InMemoryRunner
            from google.genai import types

            from agent.agent import root_agent

            runner = InMemoryRunner(agent=root_agent, app_name="nyc18_social_security")
            session = await runner.session_service.create_session(
                app_name="nyc18_social_security",
                user_id="council_officer",
            )
            prompt = (
                f"Active closing store: `{cascade['store']['name']}` (store_id='{payload.store_id}'). "
                f"Active stabilization pool: ${payload.budget_usd:,.0f}. "
                f"Officer question: {payload.question}"
            )
            content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            reply_parts: list[str] = []
            async for event in runner.run_async(
                user_id="council_officer",
                session_id=session.id,
                new_message=content,
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            reply_parts.append(part.text)
            if reply_parts:
                return JSONResponse(
                    content={
                        "mode": f"Live ADK ({os.getenv('ADK_MODEL', 'gemini-3.8-flash')}) + BigQuery Built-in MCP",
                        "answer": "\n".join(reply_parts),
                        "cites": [
                            {"id": s["id"], "name": s["name"]}
                            for s in cascade["store"]["suppliers"][:2]
                        ],
                        "cache_status": cascade["cache_status"],
                    }
                )
        except Exception as exc:
            fallback = _grounded_tool_answer(cascade, payload.question)
            fallback["adk_fallback_reason"] = str(exc)
            return JSONResponse(content=fallback)

    return JSONResponse(content=_grounded_tool_answer(cascade, payload.question))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    print(f"NYC-18 Track 3 Server starting on http://0.0.0.0:{port}")
    print(f"  Dashboard : http://localhost:{port}/")
    print(f"  ADK Web   : http://localhost:{port}/dev-ui/")
    print(f"  Project   : {get_project_id()} | Graph: {DEFAULT_DATASET}.{DEFAULT_GRAPH}")
    uvicorn.run(app, host="0.0.0.0", port=port)
