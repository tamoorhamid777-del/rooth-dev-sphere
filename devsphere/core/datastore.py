"""SQLite-backed project metadata store.

Persists parsed projects, scenes, and analysis reports so a rendered
Code City can be reopened without re-parsing.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT UNIQUE NOT NULL,
    root         TEXT NOT NULL,
    created_at   REAL NOT NULL,
    updated_at   REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scenes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER NOT NULL,
    payload      TEXT NOT NULL,
    node_count   INTEGER NOT NULL,
    created_at   REAL NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS reports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER NOT NULL,
    kind         TEXT NOT NULL,
    payload      TEXT NOT NULL,
    created_at   REAL NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
"""


class DataStore:
    """Thin, well-typed wrapper over SQLite."""

    def __init__(self, path: str | Path = ".devsphere/metadata.db") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # -- projects -----------------------------------------------------------
    def upsert_project(self, name: str, root: str) -> int:
        now = time.time()
        cur = self._conn.execute("SELECT id FROM projects WHERE name = ?", (name,))
        row = cur.fetchone()
        if row:
            self._conn.execute(
                "UPDATE projects SET root = ?, updated_at = ? WHERE id = ?",
                (root, now, row["id"]),
            )
            self._conn.commit()
            return int(row["id"])
        cur = self._conn.execute(
            "INSERT INTO projects (name, root, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (name, root, now, now),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def get_project(self, name: str) -> Optional[Dict[str, Any]]:
        cur = self._conn.execute("SELECT * FROM projects WHERE name = ?", (name,))
        row = cur.fetchone()
        return dict(row) if row else None

    def list_projects(self) -> List[Dict[str, Any]]:
        cur = self._conn.execute("SELECT * FROM projects ORDER BY updated_at DESC")
        return [dict(r) for r in cur.fetchall()]

    # -- scenes -------------------------------------------------------------
    def save_scene(self, project_id: int, scene: Dict[str, Any]) -> int:
        node_count = len(scene.get("nodes", []))
        cur = self._conn.execute(
            "INSERT INTO scenes (project_id, payload, node_count, created_at) VALUES (?, ?, ?, ?)",
            (project_id, json.dumps(scene), node_count, time.time()),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def latest_scene(self, project_id: int) -> Optional[Dict[str, Any]]:
        cur = self._conn.execute(
            "SELECT payload FROM scenes WHERE project_id = ? ORDER BY created_at DESC LIMIT 1",
            (project_id,),
        )
        row = cur.fetchone()
        return json.loads(row["payload"]) if row else None

    # -- reports ------------------------------------------------------------
    def save_report(self, project_id: int, kind: str, payload: Dict[str, Any]) -> int:
        cur = self._conn.execute(
            "INSERT INTO reports (project_id, kind, payload, created_at) VALUES (?, ?, ?, ?)",
            (project_id, kind, json.dumps(payload), time.time()),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "DataStore":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()
