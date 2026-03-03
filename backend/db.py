from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


DB_FILENAME = "presentation_cms.db"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class IdempotencyConflictError(ValueError):
    pass


@dataclass(frozen=True)
class IdempotencyResult:
    replayed: bool
    response: dict[str, Any]


class Database:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.initialize()

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    def initialize(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS workspaces (
                  id TEXT PRIMARY KEY,
                  name TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS decks (
                  id TEXT PRIMARY KEY,
                  workspace_id TEXT NOT NULL,
                  title TEXT NOT NULL,
                  description TEXT,
                  status TEXT NOT NULL DEFAULT 'draft',
                  theme_id TEXT,
                  template_id TEXT,
                  share_token TEXT UNIQUE,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(workspace_id) REFERENCES workspaces(id)
                );

                CREATE TABLE IF NOT EXISTS slides (
                  id TEXT PRIMARY KEY,
                  deck_id TEXT NOT NULL,
                  position INTEGER NOT NULL,
                  layout_id TEXT,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  UNIQUE(deck_id, position),
                  FOREIGN KEY(deck_id) REFERENCES decks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS blocks (
                  id TEXT PRIMARY KEY,
                  slide_id TEXT NOT NULL,
                  type TEXT NOT NULL,
                  slot TEXT,
                  position_json TEXT,
                  content_json TEXT,
                  style_json TEXT,
                  animation_json TEXT,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(slide_id) REFERENCES slides(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS presentation_sessions (
                  id TEXT PRIMARY KEY,
                  deck_id TEXT NOT NULL,
                  current_slide_index INTEGER NOT NULL DEFAULT 0,
                  mode TEXT NOT NULL DEFAULT 'present',
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(deck_id) REFERENCES decks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS workflow_runs (
                  id TEXT PRIMARY KEY,
                  deck_id TEXT NOT NULL,
                  workspace_id TEXT NOT NULL,
                  input_json TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(deck_id) REFERENCES decks(id)
                );

                CREATE TABLE IF NOT EXISTS idempotency_records (
                  key TEXT PRIMARY KEY,
                  scope TEXT NOT NULL,
                  input_hash TEXT NOT NULL,
                  response_json TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                  id TEXT PRIMARY KEY,
                  actor TEXT NOT NULL,
                  action TEXT NOT NULL,
                  entity_id TEXT,
                  payload_json TEXT,
                  created_at TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def ensure_workspace(self, workspace_id: str, name: str) -> None:
        ts = utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO workspaces(id, name, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  name=excluded.name,
                  updated_at=excluded.updated_at
                """,
                (workspace_id, name, ts, ts),
            )
            self._conn.commit()

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        with self._lock:
            self._conn.execute(sql, params)
            self._conn.commit()

    def execute_many(self, sql: str, seq_params: list[tuple[Any, ...]]) -> None:
        with self._lock:
            self._conn.executemany(sql, seq_params)
            self._conn.commit()

    def transact(self, fn: Callable[[sqlite3.Connection], Any]) -> Any:
        with self._lock:
            try:
                result = fn(self._conn)
                self._conn.commit()
                return result
            except Exception:
                self._conn.rollback()
                raise

    def idempotent(
        self,
        *,
        scope: str,
        key: str | None,
        payload: dict[str, Any],
        execute_fn: Callable[[], dict[str, Any]],
    ) -> IdempotencyResult:
        if not key:
            return IdempotencyResult(replayed=False, response=execute_fn())

        storage_key = f"{scope}:{key}"
        payload_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

        with self._lock:
            existing = self._conn.execute(
                "SELECT input_hash, response_json FROM idempotency_records WHERE key = ?",
                (storage_key,),
            ).fetchone()
            if existing:
                if existing["input_hash"] != payload_hash:
                    raise IdempotencyConflictError(
                        "Idempotency key already used with different payload"
                    )
                response = json.loads(existing["response_json"])
                return IdempotencyResult(replayed=True, response=response)

            response = execute_fn()
            self._conn.execute(
                """
                INSERT INTO idempotency_records(key, scope, input_hash, response_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (storage_key, scope, payload_hash, json.dumps(response), utc_now()),
            )
            self._conn.commit()
            return IdempotencyResult(replayed=False, response=response)


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def parse_json_field(raw: str | None) -> Any:
    if not raw:
        return None
    return json.loads(raw)
