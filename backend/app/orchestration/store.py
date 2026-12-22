"""SQLite-backed persistent research jobs, logs, cache metadata, and cost ledger."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

def default_db_path() -> Path:
    return Path(os.getenv("GAPSCOUT_RESEARCH_DB") or (DATA_DIR / "research_jobs.sqlite"))


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class ResearchStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    result_json TEXT,
                    cost_usd REAL NOT NULL DEFAULT 0,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    level TEXT NOT NULL,
                    event TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cache (
                    cache_key TEXT PRIMARY KEY,
                    data_origin TEXT NOT NULL,
                    licensing_json TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT
                );
                """
            )

    def create_job(self, request: dict[str, Any]) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        now = utcnow()
        state = {
            "completed_tasks": [],
            "outputs": {},
            "iterations": 0,
            "retries": {},
            "approval": {"required": False, "granted": False, "reasons": []},
        }
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO jobs (id, status, request_json, state_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                (job_id, "queued", json.dumps(request), json.dumps(state), now, now),
            )
        self.log(job_id, "info", "job_created", {"request": request})
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return self._row_to_job(row)

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_job(row) for row in rows]

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        state: dict[str, Any] | None = None,
        result: dict[str, Any] | None = None,
        cost_usd: float | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        job = self.get_job(job_id)
        if job is None:
            raise KeyError(job_id)
        now = utcnow()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE jobs
                SET status = ?, state_json = ?, result_json = ?, cost_usd = ?, error = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    status or job["status"],
                    json.dumps(state if state is not None else job["state"]),
                    json.dumps(result) if result is not None else (json.dumps(job["result"]) if job.get("result") else None),
                    job["cost_usd"] if cost_usd is None else cost_usd,
                    error if error is not None else job.get("error"),
                    now,
                    job_id,
                ),
            )
        return self.get_job(job_id)

    def log(self, job_id: str, level: str, event: str, payload: dict[str, Any] | None = None) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO logs (job_id, ts, level, event, payload_json) VALUES (?,?,?,?,?)",
                (job_id, utcnow(), level, event, json.dumps(payload or {})),
            )

    def logs(self, job_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM logs WHERE job_id = ? ORDER BY id", (job_id,)).fetchall()
        return [
            {
                "id": row["id"],
                "job_id": row["job_id"],
                "ts": row["ts"],
                "level": row["level"],
                "event": row["event"],
                "payload": json.loads(row["payload_json"]),
            }
            for row in rows
        ]

    def cache_get(self, cache_key: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM cache WHERE cache_key = ?", (cache_key,)).fetchone()
        if row is None:
            return None
        expires = row["expires_at"]
        if expires and expires < utcnow():
            return None
        licensing = json.loads(row["licensing_json"])
        if not licensing.get("cache_permitted", False):
            return None
        return {
            "cache_key": cache_key,
            "data_origin": row["data_origin"],
            "licensing": licensing,
            "payload": json.loads(row["payload_json"]),
        }

    def cache_put(self, cache_key: str, payload: dict[str, Any], licensing: dict[str, Any], data_origin: str) -> None:
        if not licensing.get("cache_permitted", False):
            return
        ttl = licensing.get("cache_ttl_seconds")
        expires = None
        if ttl:
            expires = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() + int(ttl), tz=timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO cache (cache_key, data_origin, licensing_json, payload_json, created_at, expires_at)
                VALUES (?,?,?,?,?,?)
                """,
                (cache_key, data_origin, json.dumps(licensing), json.dumps(payload), utcnow(), expires),
            )

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "status": row["status"],
            "request": json.loads(row["request_json"]),
            "state": json.loads(row["state_json"]),
            "result": json.loads(row["result_json"]) if row["result_json"] else None,
            "cost_usd": row["cost_usd"],
            "error": row["error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
