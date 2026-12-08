"""Google Cloud BigQuery Built-in Managed MCP Server integration for ADK.

Connects ADK agents directly to `https://bigquery.googleapis.com/mcp` over
Streamable HTTP using auto-refreshing OAuth2 credentials (`x-goog-user-project`)
and built-in L1 tool-list caching (`tool_list_cache_ttl_seconds=1800`).
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset

from backend.gcp_auth import get_access_token, get_project_id

BIGQUERY_MCP_URL = os.getenv("BIGQUERY_MCP_URL", "https://bigquery.googleapis.com/mcp")
MCP_TOOL_FILTER = ["list_dataset_ids", "list_table_ids", "get_table_info", "execute_sql_readonly"]


def _bq_mcp_headers(context: Any = None) -> dict[str, str]:
    """Provides auto-refreshed OAuth2 headers for BigQuery Built-in MCP."""
    return {
        "Authorization": f"Bearer {get_access_token()}",
        "x-goog-user-project": get_project_id(),
        "Content-Type": "application/json",
    }


def build_bigquery_mcp_toolset(
    tool_filter: list[str] | None = None,
    cache_ttl_seconds: float = 1800.0,
) -> McpToolset:
    """Returns a managed BigQuery MCP toolset for use in Google ADK LlmAgents."""
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=BIGQUERY_MCP_URL,
            timeout=30.0,
        ),
        header_provider=_bq_mcp_headers,
        tool_filter=tool_filter or MCP_TOOL_FILTER,
        tool_list_cache_ttl_seconds=cache_ttl_seconds,
    )


async def probe_bigquery_mcp() -> dict[str, Any]:
    """Tests live connectivity and tool discovery against BigQuery Built-in MCP."""
    toolset = build_bigquery_mcp_toolset()
    try:
        tools = await toolset.get_tools()
        return {
            "status": "CONNECTED",
            "endpoint": BIGQUERY_MCP_URL,
            "project_id": get_project_id(),
            "tools": [t.name for t in tools],
        }
    except Exception as exc:
        return {
            "status": "UNAVAILABLE",
            "endpoint": BIGQUERY_MCP_URL,
            "project_id": get_project_id(),
            "error": str(exc),
        }
    finally:
        try:
            await toolset.close()
        except Exception:
            pass
