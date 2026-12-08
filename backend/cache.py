"""3-Tier Cache Layer for NYC-18 Track 3 (L1 Schema, L2 GQL Results, L3 Memos).

Architecture:
  - L1 (Schema / DDL Cache): In-memory TTL (30m) holding `LocalEconomy` DDL and
    property lists so ADK agents skip redundant schema introspection turns.
  - L2 (GQL Subgraph & Query Cache): In-memory LRU/TTL (<5ms hits) backed by a
    persistent BigQuery table (`a4i_econ.agent_query_cache`) so cold ~7s
    multi-hop GQL traversals become instant across UI clicks and restarts.
  - L3 (Verified NL-to-GQL & Council Memo Cache): Keyed by normalized intent /
    `(store_id, budget_usd, weights_hash)` with `force_refresh` bypass.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Any

from google.cloud import bigquery

from backend.gcp_auth import DEFAULT_DATASET, get_bigquery_client, get_project_id

CACHE_TABLE_NAME = os.getenv("BQ_CACHE_TABLE", "agent_query_cache")
ENABLE_BQ_PERSISTENT_CACHE = os.getenv("ENABLE_BQ_PERSISTENT_CACHE", "true").lower() == "true"


def make_cache_key(prefix: str, payload: Any) -> str:
    """Creates a deterministic SHA-256 cache key."""
    serialized = json.dumps(payload, sort_keys=True, default=str)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}:{digest}"


class ThreeTierCache:
    """Thread-safe L1/L2/L3 cache with optional BigQuery table persistence."""

    def __init__(
        self,
        max_memory_items: int = 256,
        l1_ttl_sec: int = 1800,
        l2_ttl_sec: int = 900,
        l3_ttl_sec: int = 900,
        bq_ttl_sec: int = 21600,
        enable_bq_persistence: bool = ENABLE_BQ_PERSISTENT_CACHE,
    ) -> None:
        self._lock = threading.RLock()
        self._max_items = max_memory_items
        self._ttl_by_tier = {"L1": l1_ttl_sec, "L2": l2_ttl_sec, "L3": l3_ttl_sec}
        self._bq_ttl_sec = bq_ttl_sec
        self._enable_bq = enable_bq_persistence
        self._bq_table_ready = False

        # OrderedDict[key, (expires_at_epoch, tier, value)]
        self._mem: OrderedDict[str, tuple[float, str, Any]] = OrderedDict()
        self._stats: dict[str, Any] = {
            "L1_hits": 0,
            "L1_misses": 0,
            "L2_mem_hits": 0,
            "L2_bq_hits": 0,
            "L2_misses": 0,
            "L3_mem_hits": 0,
            "L3_bq_hits": 0,
            "L3_misses": 0,
            "bq_writes": 0,
            "bq_errors": 0,
        }

    def _table_fqn(self) -> str:
        return f"{get_project_id()}.{DEFAULT_DATASET}.{CACHE_TABLE_NAME}"

    def _ensure_bq_table(self) -> bool:
        """Creates `a4i_econ.agent_query_cache` idempotently if missing."""
        if not self._enable_bq:
            return False
        if self._bq_table_ready:
            return True
        try:
            client = get_bigquery_client()
            table_id = self._table_fqn()
            schema = [
                bigquery.SchemaField("cache_key", "STRING", mode="REQUIRED"),
                bigquery.SchemaField("tier", "STRING", mode="REQUIRED"),
                bigquery.SchemaField("payload_json", "STRING", mode="REQUIRED"),
                bigquery.SchemaField("created_at", "TIMESTAMP", mode="REQUIRED"),
                bigquery.SchemaField("expires_at", "TIMESTAMP", mode="REQUIRED"),
            ]
            table = bigquery.Table(table_id, schema=schema)
            table.description = (
                "Persistent L2/L3 cache for NYC-18 Track 3 BigQuery GQL cascades, "
                "agent-authored queries, and Friday Council Grant Memos."
            )
            client.create_table(table, exists_ok=True)
            self._bq_table_ready = True
            return True
        except Exception:
            self._stats["bq_errors"] += 1
            return False

    def _put_mem(self, key: str, tier: str, value: Any, ttl_sec: int | None = None) -> None:
        ttl = ttl_sec if ttl_sec is not None else self._ttl_by_tier.get(tier, 900)
        expires_at = time.time() + ttl
        with self._lock:
            self._mem[key] = (expires_at, tier, value)
            self._mem.move_to_end(key)
            while len(self._mem) > self._max_items:
                self._mem.popitem(last=False)

    def _get_mem(self, key: str) -> tuple[bool, Any]:
        now = time.time()
        with self._lock:
            entry = self._mem.get(key)
            if not entry:
                return False, None
            expires_at, _, value = entry
            if now >= expires_at:
                self._mem.pop(key, None)
                return False, None
            self._mem.move_to_end(key)
            return True, value

    def _get_bq(self, key: str) -> tuple[bool, Any]:
        if not self._enable_bq or not self._ensure_bq_table():
            return False, None
        try:
            client = get_bigquery_client()
            sql = f"""
            SELECT payload_json
            FROM `{self._table_fqn()}`
            WHERE cache_key = @cache_key
              AND expires_at > CURRENT_TIMESTAMP()
            ORDER BY created_at DESC
            LIMIT 1
            """
            job_cfg = bigquery.QueryJobConfig(
                query_parameters=[bigquery.ScalarQueryParameter("cache_key", "STRING", key)],
                use_query_cache=True,
            )
            rows = list(client.query(sql, job_config=job_cfg).result())
            if not rows:
                return False, None
            return True, json.loads(rows[0].payload_json)
        except Exception:
            self._stats["bq_errors"] += 1
            return False, None

    def _put_bq(self, key: str, tier: str, value: Any) -> None:
        if not self._enable_bq or tier == "L1" or not self._ensure_bq_table():
            return
        try:
            client = get_bigquery_client()
            now_dt = datetime.now(timezone.utc)
            exp_dt = now_dt + timedelta(seconds=self._bq_ttl_sec)
            serialized = json.dumps(value, default=str)
            sql = f"""
            INSERT INTO `{self._table_fqn()}`
              (cache_key, tier, payload_json, created_at, expires_at)
            VALUES (@cache_key, @tier, @payload_json, @created_at, @expires_at)
            """
            job_cfg = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("cache_key", "STRING", key),
                    bigquery.ScalarQueryParameter("tier", "STRING", tier),
                    bigquery.ScalarQueryParameter("payload_json", "STRING", serialized),
                    bigquery.ScalarQueryParameter("created_at", "TIMESTAMP", now_dt),
                    bigquery.ScalarQueryParameter("expires_at", "TIMESTAMP", exp_dt),
                ]
            )
            client.query(sql, job_config=job_cfg).result()
            self._stats["bq_writes"] += 1
        except Exception:
            self._stats["bq_errors"] += 1

    def get(
        self,
        key: str,
        tier: str = "L2",
        force_refresh: bool = False,
    ) -> tuple[Any | None, str]:
        """Returns `(value, hit_source)` where `hit_source` is `MISS` or tier name."""
        if force_refresh:
            return None, "BYPASS"

        found, val = self._get_mem(key)
        if found:
            if tier == "L1":
                self._stats["L1_hits"] += 1
                return val, "L1_SCHEMA_HIT"
            if tier == "L3":
                self._stats["L3_mem_hits"] += 1
                return val, "L3_MEM_HIT"
            self._stats["L2_mem_hits"] += 1
            return val, "L2_MEM_HIT"

        if tier in ("L2", "L3") and self._enable_bq:
            bq_found, bq_val = self._get_bq(key)
            if bq_found:
                self._put_mem(key, tier, bq_val)
                if tier == "L3":
                    self._stats["L3_bq_hits"] += 1
                    return bq_val, "L3_BQ_HIT"
                self._stats["L2_bq_hits"] += 1
                return bq_val, "L2_BQ_HIT"

        if tier == "L1":
            self._stats["L1_misses"] += 1
        elif tier == "L3":
            self._stats["L3_misses"] += 1
        else:
            self._stats["L2_misses"] += 1
        return None, "MISS"

    def set(
        self,
        key: str,
        value: Any,
        tier: str = "L2",
        persist_bq: bool = True,
    ) -> None:
        """Writes value to in-memory cache and asynchronously/safely to BQ L2/L3."""
        self._put_mem(key, tier, value)
        if persist_bq and tier in ("L2", "L3") and self._enable_bq:
            # Persist in a daemon thread so UI responses return immediately.
            threading.Thread(
                target=self._put_bq,
                args=(key, tier, value),
                daemon=True,
            ).start()

    def clear_memory(self) -> None:
        with self._lock:
            self._mem.clear()

    def status(self) -> dict[str, Any]:
        with self._lock:
            mem_count = len(self._mem)
            tier_counts: dict[str, int] = {"L1": 0, "L2": 0, "L3": 0}
            for _, t, _ in self._mem.values():
                tier_counts[t] = tier_counts.get(t, 0) + 1
        return {
            "memory_entries": mem_count,
            "entries_by_tier": tier_counts,
            "bq_persistence_enabled": self._enable_bq,
            "bq_cache_table": self._table_fqn() if self._enable_bq else None,
            "stats": dict(self._stats),
        }


# Process-wide singleton shared by FastAPI routes and ADK agent tools.
GLOBAL_CACHE = ThreeTierCache()
