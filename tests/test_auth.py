"""Tests for simple authentication layer and session gating in Track 3."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from frontend.server import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, follow_redirects=False)


def test_unauthenticated_dashboard_redirects_to_login(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 303
    assert res.headers["location"] == "/login"


def test_login_page_renders_cleanly(client: TestClient) -> None:
    res = client.get("/login")
    assert res.status_code == 200
    assert "Corridor Grant Advisor" in res.text
    assert "officer@sf.gov" in res.text


def test_login_invalid_credentials_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/login",
        json={"username": "officer@sf.gov", "password": "wrong_password"},
    )
    assert res.status_code == 401
    assert "Invalid" in res.json().get("detail", "")


def test_login_success_and_authenticated_access(client: TestClient) -> None:
    # 1. Login with demo credentials
    res = client.post(
        "/api/login",
        json={"username": "officer@sf.gov", "password": "mission2026"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["user"] == "officer@sf.gov"

    # Verify session_id cookie set
    cookies = res.cookies
    assert "session_id" in cookies
    session_id = cookies["session_id"]

    # 2. Check /api/me
    client.cookies.set("session_id", session_id)
    me_res = client.get("/api/me")
    assert me_res.status_code == 200
    assert me_res.json()["authenticated"] is True
    assert me_res.json()["user"] == "officer@sf.gov"

    # 3. Access dashboard / with cookie
    dash_res = client.get("/")
    assert dash_res.status_code == 200
    assert "Corridor Grant Advisor" in dash_res.text

    # 4. Logout clears session
    logout_res = client.get("/logout")
    assert logout_res.status_code == 303
    assert logout_res.headers["location"] == "/login"
