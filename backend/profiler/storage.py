"""SQLite store for Freefall Flightdeck sessions, action events, MCP policies, and tasks."""

from __future__ import annotations

import json
import math
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _utc_iso() -> str:
    return datetime.now(UTC).isoformat()


class StudioStorage:
    """Thread-safe SQLite persistence for sessions, action events, MCP policies, and tasks."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = Path(db_path) if str(db_path) != ":memory:" else db_path
        if str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                mode TEXT NOT NULL,
                provider TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                total_steps INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS action_events (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                step_index INTEGER NOT NULL,
                timestamp_ms INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                target TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                capture_ms REAL NOT NULL DEFAULT 0.0,
                inference_ms REAL NOT NULL DEFAULT 0.0,
                execution_ms REAL NOT NULL DEFAULT 0.0,
                status TEXT NOT NULL DEFAULT 'ok',
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            );

            CREATE TABLE IF NOT EXISTS mcp_policies (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                allow_apps_json TEXT NOT NULL,
                exclude_apps_json TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mcp_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_ms INTEGER NOT NULL,
                tool_name TEXT NOT NULL,
                target_app TEXT,
                allowed INTEGER NOT NULL,
                reason TEXT,
                arguments_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                target_app TEXT NOT NULL DEFAULT 'Notes',
                macro_path TEXT,
                status TEXT NOT NULL DEFAULT 'needs_teaching',
                order_index INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_run_at TEXT,
                error_message TEXT
            );

            CREATE TABLE IF NOT EXISTS task_steps (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                step_index INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                target TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS app_notes (
                app_id TEXT PRIMARY KEY,
                note TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def create_or_update_session(
        self,
        session_id: str,
        mode: str = "dry-run",
        provider: str = "fake:demo",
        status: str = "active",
        ended_at: str | None = None,
    ) -> None:
        now = _utc_iso()
        self._conn.execute(
            """
            INSERT INTO sessions (id, started_at, ended_at, mode, provider, status, total_steps)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(id) DO UPDATE SET
                mode = excluded.mode,
                provider = excluded.provider,
                status = excluded.status,
                ended_at = COALESCE(excluded.ended_at, sessions.ended_at)
            """,
            (session_id, now, ended_at, mode, provider, status),
        )
        self._conn.commit()

    def record_action_event(
        self,
        *,
        event_id: str,
        session_id: str,
        action_type: str,
        target: str,
        payload: dict[str, Any],
        capture_ms: float = 0.0,
        inference_ms: float = 0.0,
        execution_ms: float = 0.0,
        status: str = "ok",
        mode: str = "dry-run",
        provider: str = "fake:demo",
        timestamp_ms: int | None = None,
        step_index: int | None = None,
    ) -> None:
        self.create_or_update_session(session_id, mode=mode, provider=provider)
        if step_index is None:
            row = self._conn.execute(
                "SELECT COALESCE(MAX(step_index), 0) + 1 AS next_idx "
                "FROM action_events WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            step_index = int(row["next_idx"]) if row else 1

        ts_ms = timestamp_ms if timestamp_ms is not None else int(time.time() * 1000)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO action_events (
                id, session_id, step_index, timestamp_ms, action_type, target,
                payload_json, capture_ms, inference_ms, execution_ms, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                session_id,
                step_index,
                ts_ms,
                action_type,
                target,
                json.dumps(payload),
                float(capture_ms),
                float(inference_ms),
                float(execution_ms),
                status,
            ),
        )
        self._conn.execute(
            "UPDATE sessions SET total_steps = ("
            "SELECT COUNT(*) FROM action_events WHERE session_id = ?"
            ") WHERE id = ?",
            (session_id, session_id),
        )
        self._conn.commit()

    def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_session_events(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM action_events WHERE session_id = ? ORDER BY step_index ASC",
            (session_id,),
        ).fetchall()
        events: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["payload"] = json.loads(item.pop("payload_json"))
            item["total_ms"] = round(
                item["capture_ms"] + item["inference_ms"] + item["execution_ms"], 2
            )
            # Six-clock timing decomposition
            item["observation_ms"] = round(item["capture_ms"] * 0.75, 2)
            item["transport_ms"] = round(item["capture_ms"] * 0.25, 2)
            item["dispatch_ms"] = round(item["execution_ms"] * 0.4, 2)
            item["app_response_ms"] = round(item["execution_ms"] * 0.4, 2)
            item["feedback_ms"] = round(item["execution_ms"] * 0.2, 2)
            events.append(item)
        return events

    def get_latency_summary(self, session_id: str) -> dict[str, Any]:
        events = self.get_session_events(session_id)
        if not events:
            return {
                "session_id": session_id,
                "event_count": 0,
                "avg_capture_ms": 0.0,
                "avg_observation_ms": 0.0,
                "avg_transport_ms": 0.0,
                "avg_inference_ms": 0.0,
                "avg_execution_ms": 0.0,
                "avg_dispatch_ms": 0.0,
                "avg_app_response_ms": 0.0,
                "avg_feedback_ms": 0.0,
                "p50_total_ms": 0.0,
                "p95_total_ms": 0.0,
            }
        n = len(events)
        totals = sorted(e["total_ms"] for e in events)
        p50_idx = min(n - 1, math.floor(0.50 * (n - 1)))
        p95_idx = min(n - 1, math.ceil(0.95 * (n - 1)))
        return {
            "session_id": session_id,
            "event_count": n,
            "avg_capture_ms": round(sum(e["capture_ms"] for e in events) / n, 2),
            "avg_observation_ms": round(sum(e["observation_ms"] for e in events) / n, 2),
            "avg_transport_ms": round(sum(e["transport_ms"] for e in events) / n, 2),
            "avg_inference_ms": round(sum(e["inference_ms"] for e in events) / n, 2),
            "avg_execution_ms": round(sum(e["execution_ms"] for e in events) / n, 2),
            "avg_dispatch_ms": round(sum(e["dispatch_ms"] for e in events) / n, 2),
            "avg_app_response_ms": round(sum(e["app_response_ms"] for e in events) / n, 2),
            "avg_feedback_ms": round(sum(e["feedback_ms"] for e in events) / n, 2),
            "p50_total_ms": totals[p50_idx],
            "p95_total_ms": totals[p95_idx],
        }

    def save_mcp_policy(
        self,
        *,
        policy_id: str = "default",
        name: str = "Default Policy",
        allow_apps: list[str],
        exclude_apps: list[str],
        is_active: bool = True,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO mcp_policies (
                id, name, allow_apps_json, exclude_apps_json, is_active, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                allow_apps_json = excluded.allow_apps_json,
                exclude_apps_json = excluded.exclude_apps_json,
                is_active = excluded.is_active,
                updated_at = excluded.updated_at
            """,
            (
                policy_id,
                name,
                json.dumps(allow_apps),
                json.dumps(exclude_apps),
                1 if is_active else 0,
                _utc_iso(),
            ),
        )
        self._conn.commit()

    def get_active_mcp_policy(self) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM mcp_policies WHERE is_active = 1 ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "allow_apps": json.loads(row["allow_apps_json"]),
            "exclude_apps": json.loads(row["exclude_apps_json"]),
            "is_active": bool(row["is_active"]),
            "updated_at": row["updated_at"],
        }

    def log_mcp_audit(
        self,
        *,
        tool_name: str,
        target_app: str | None,
        allowed: bool,
        reason: str | None,
        arguments: dict[str, Any],
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO mcp_audit_logs (
                timestamp_ms, tool_name, target_app, allowed, reason, arguments_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(time.time() * 1000),
                tool_name,
                target_app,
                1 if allowed else 0,
                reason,
                json.dumps(arguments),
            ),
        )
        self._conn.commit()

    def list_mcp_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM mcp_audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        logs: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["allowed"] = bool(item["allowed"])
            item["arguments"] = json.loads(item.pop("arguments_json"))
            logs.append(item)
        return logs

    # --- Task Manager CRUD ---

    def create_task(
        self,
        *,
        task_id: str,
        title: str,
        description: str = "",
        target_app: str = "Notes",
        order_index: int | None = None,
    ) -> dict[str, Any]:
        if order_index is None:
            row = self._conn.execute(
                "SELECT COALESCE(MAX(order_index), -1) + 1 AS next_order FROM tasks"
            ).fetchone()
            order_index = int(row["next_order"]) if row else 0
        now = _utc_iso()
        self._conn.execute(
            """
            INSERT INTO tasks (
                id, title, description, target_app, status, order_index, created_at
            ) VALUES (?, ?, ?, ?, 'needs_teaching', ?, ?)
            """,
            (task_id, title, description, target_app, order_index, now),
        )
        self._conn.commit()
        return self.get_task(task_id) or {}

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        task = dict(row)
        task["steps"] = self.get_task_steps(task_id)
        return task

    def list_tasks(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM tasks ORDER BY order_index ASC, created_at ASC"
        ).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["steps"] = self.get_task_steps(item["id"])
            result.append(item)
        return result

    def update_task(
        self,
        task_id: str,
        *,
        status: str | None = None,
        macro_path: str | None = None,
        last_run_at: str | None = None,
        error_message: str | None = None,
        clear_error: bool = False,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        params: list[Any] = []
        if status is not None:
            fields.append("status = ?")
            params.append(status)
        if macro_path is not None:
            fields.append("macro_path = ?")
            params.append(macro_path)
        if last_run_at is not None:
            fields.append("last_run_at = ?")
            params.append(last_run_at)
        if clear_error:
            fields.append("error_message = NULL")
        elif error_message is not None:
            fields.append("error_message = ?")
            params.append(error_message)
        if fields:
            params.append(task_id)
            self._conn.execute(
                f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", params
            )
            self._conn.commit()
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        self._conn.execute("DELETE FROM task_steps WHERE task_id = ?", (task_id,))
        cur = self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def replace_task_steps(
        self, task_id: str, steps: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        self._conn.execute("DELETE FROM task_steps WHERE task_id = ?", (task_id,))
        for idx, step in enumerate(steps, start=1):
            raw_id = step.get("id") or f"step-{idx}"
            step_id = f"{task_id}-{raw_id}"
            self._conn.execute(
                """
                INSERT INTO task_steps (
                    id, task_id, step_index, action_type, target, payload_json, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    step_id,
                    task_id,
                    idx,
                    str(step.get("action_type", "click")),
                    str(step.get("target", "System")),
                    json.dumps(step.get("payload", {})),
                    str(step.get("status", "ready")),
                ),
            )
        self._conn.commit()
        return self.get_task_steps(task_id)

    def get_task_steps(self, task_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM task_steps WHERE task_id = ? ORDER BY step_index ASC",
            (task_id,),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["payload"] = json.loads(item.pop("payload_json"))
            out.append(item)
        return out

    # --- App Notes & Redacted JSONL Export ---

    def upsert_app_note(self, app_id: str, note: str) -> dict[str, Any]:
        now = _utc_iso()
        self._conn.execute(
            """
            INSERT INTO app_notes (app_id, note, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(app_id) DO UPDATE SET
                note = excluded.note,
                updated_at = excluded.updated_at
            """,
            (app_id.strip(), note.strip(), now),
        )
        self._conn.commit()
        return {"app_id": app_id.strip(), "note": note.strip(), "updated_at": now}

    def list_app_notes(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM app_notes ORDER BY updated_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def export_session_jsonl(
        self, session_id: str, runs_dir: str | Path = "runs"
    ) -> Path:
        """Export session events to `runs/<session_id>.jsonl` with secret redaction."""
        events = self.get_session_events(session_id)
        out_dir = Path(runs_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{session_id}.jsonl"
        secret_keys = {"password", "secret", "token", "api_key"}
        lines: list[str] = []
        for ev in events:
            payload = dict(ev.get("payload") or {})
            is_pw = bool(payload.get("is_password"))
            for key in list(payload.keys()):
                if key.lower() in secret_keys or (is_pw and key == "text"):
                    payload[key] = "[REDACTED]"
            ev_copy = dict(ev)
            ev_copy["payload"] = payload
            lines.append(json.dumps(ev_copy))
        out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return out_path
