"""GCP credential and BigQuery client helpers with local gcloud CLI fallback.

On Cloud Run and Cloud Shell, Application Default Credentials (ADC) are used
natively. On developer laptops where only `gcloud auth login` has been run,
this module transparently mints short-lived OAuth2 tokens from `gcloud auth
print-access-token` so BigQuery Python SDK and BigQuery Built-in MCP work
seamlessly during local validation.
"""

from __future__ import annotations

import os
import subprocess
import time
from typing import Any

import google.auth
import google.auth.transport.requests
from google.auth.exceptions import DefaultCredentialsError
from google.cloud import bigquery
from google.oauth2.credentials import Credentials

DEFAULT_DATASET = os.getenv("DATASET", "a4i_econ")
DEFAULT_GRAPH = os.getenv("GRAPH_NAME", "LocalEconomy")
DEFAULT_CORRIDOR = os.getenv("CORRIDOR", "Mission Street")
DEFAULT_BUDGET_USD = int(os.getenv("DEFAULT_BUDGET_USD", "150000"))

_CACHED_PROJECT: str | None = None
_CACHED_BQ_CLIENT: bigquery.Client | None = None
_CLI_TOKEN: str | None = None
_CLI_TOKEN_EXPIRY: float = 0.0


def get_project_id() -> str:
    """Resolves the active GCP project ID from env, ADC, or gcloud config."""
    global _CACHED_PROJECT
    if _CACHED_PROJECT:
        return _CACHED_PROJECT

    env_proj = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCP_PROJECT")
    if env_proj:
        _CACHED_PROJECT = env_proj.strip()
        return _CACHED_PROJECT

    try:
        _, adc_proj = google.auth.default()
        if adc_proj:
            _CACHED_PROJECT = adc_proj
            return _CACHED_PROJECT
    except DefaultCredentialsError:
        pass

    try:
        out = subprocess.check_output(
            ["gcloud", "config", "get-value", "project"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        if out and out != "(unset)":
            _CACHED_PROJECT = out
            return _CACHED_PROJECT
    except Exception:
        pass

    return "qwiklabs-gcp-00-73b233a8c272"


def _get_gcloud_cli_token() -> str:
    """Fetches and short-caches an OAuth2 access token from the gcloud CLI."""
    global _CLI_TOKEN, _CLI_TOKEN_EXPIRY
    now = time.time()
    if _CLI_TOKEN and now < _CLI_TOKEN_EXPIRY:
        return _CLI_TOKEN

    token = subprocess.check_output(
        ["gcloud", "auth", "print-access-token"],
        stderr=subprocess.DEVNULL,
        text=True,
        timeout=10,
    ).strip()
    _CLI_TOKEN = token
    # gcloud access tokens live ~60 min; refresh conservatively every 25 min.
    _CLI_TOKEN_EXPIRY = now + 1500
    return token


class _GcloudRefreshableCredentials(Credentials):
    """Lightweight OAuth2 Credentials backed by `gcloud auth print-access-token`."""

    def __init__(self) -> None:
        super().__init__(token=_get_gcloud_cli_token())

    def refresh(self, request: Any) -> None:
        global _CLI_TOKEN_EXPIRY
        _CLI_TOKEN_EXPIRY = 0.0
        self.token = _get_gcloud_cli_token()


def get_credentials() -> tuple[Any, str]:
    """Returns `(credentials, project_id)` using ADC first, then gcloud CLI."""
    project_id = get_project_id()
    try:
        creds, adc_proj = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        return creds, (os.getenv("GOOGLE_CLOUD_PROJECT") or adc_proj or project_id)
    except DefaultCredentialsError:
        return _GcloudRefreshableCredentials(), project_id


def get_access_token() -> str:
    """Returns a fresh OAuth2 bearer token suitable for BigQuery Built-in MCP."""
    creds, _ = get_credentials()
    if not getattr(creds, "valid", False) or not getattr(creds, "token", None):
        creds.refresh(google.auth.transport.requests.Request())
    return str(creds.token)


def get_bigquery_client() -> bigquery.Client:
    """Returns a singleton BigQuery client configured for the active project."""
    global _CACHED_BQ_CLIENT
    if _CACHED_BQ_CLIENT is not None:
        return _CACHED_BQ_CLIENT
    creds, project_id = get_credentials()
    _CACHED_BQ_CLIENT = bigquery.Client(project=project_id, credentials=creds)
    return _CACHED_BQ_CLIENT
