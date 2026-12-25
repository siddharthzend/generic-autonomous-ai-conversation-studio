from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional
from uuid import uuid4


class ConversationDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'created',
                    configuration TEXT NOT NULL,
                    total_input_tokens INTEGER NOT NULL DEFAULT 0,
                    total_output_tokens INTEGER NOT NULL DEFAULT 0,
                    estimated_cost REAL NOT NULL DEFAULT 0,
                    current_speaker TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    speaker TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    model TEXT,
                    input_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    bookmarked INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(session_id) REFERENCES sessions(id)
                );
                CREATE TABLE IF NOT EXISTS presets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    configuration TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS discovery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    description TEXT NOT NULL,
                    message_id INTEGER,
                    timestamp TEXT NOT NULL
                );
                """
            )
            session_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "current_speaker" not in session_columns:
                connection.execute(
                    "ALTER TABLE sessions ADD COLUMN current_speaker TEXT NOT NULL DEFAULT ''"
                )
            if "last_error" not in session_columns:
                connection.execute(
                    "ALTER TABLE sessions ADD COLUMN last_error TEXT NOT NULL DEFAULT ''"
                )
            if "client_id" not in session_columns:
                connection.execute(
                    "ALTER TABLE sessions ADD COLUMN client_id TEXT NOT NULL DEFAULT ''"
                )

    def create_session(self, configuration: dict, client_id: str = "") -> str:
        session_id = str(uuid4())
        now = self._now()
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO sessions(id, created_at, updated_at, status, configuration, client_id) "
                "VALUES (?, ?, ?, 'created', ?, ?)",
                (session_id, now, now, json.dumps(configuration), client_id),
            )
        return session_id

    def spent_today(self) -> float:
        with self._connect() as connection:
            return connection.execute(
                "SELECT COALESCE(SUM(estimated_cost), 0) FROM sessions WHERE created_at >= ?",
                (self._now()[:10],),
            ).fetchone()[0]

    def sessions_today(self, client_id: str) -> int:
        with self._connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM sessions WHERE client_id = ? AND created_at >= ?",
                (client_id, self._now()[:10]),
            ).fetchone()[0]

    def update_session(
        self,
        session_id: str,
        *,
        status: Optional[str] = None,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        estimated_cost: Optional[float] = None,
        configuration: Optional[dict] = None,
        current_speaker: Optional[str] = None,
        last_error: Optional[str] = None,
    ) -> None:
        fields = []
        values = []
        for name, value in (
            ("status", status),
            ("total_input_tokens", input_tokens),
            ("total_output_tokens", output_tokens),
            ("estimated_cost", estimated_cost),
            ("configuration", json.dumps(configuration) if configuration is not None else None),
            ("current_speaker", current_speaker),
            ("last_error", last_error),
        ):
            if value is not None:
                fields.append(f"{name} = ?")
                values.append(value)
        if not fields:
            return
        fields.append("updated_at = ?")
        values.append(self._now())
        values.append(session_id)
        with self._connect() as connection:
            connection.execute(
                f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?",
                values,
            )

    def add_message(
        self,
        session_id: str,
        speaker: str,
        content: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO messages
                   (session_id, speaker, content, timestamp, model, input_tokens, output_tokens)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (session_id, speaker, content, self._now(), model, input_tokens, output_tokens),
            )
            connection.execute(
                "UPDATE sessions SET updated_at = ?, status = 'running' WHERE id = ?",
                (self._now(), session_id),
            )
            return int(cursor.lastrowid)

    def get_messages(self, session_id: str) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_sessions(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM sessions ORDER BY created_at DESC"
            ).fetchall()
            sessions = []
            for row in rows:
                item = dict(row)
                item["configuration"] = json.loads(item["configuration"])
                sessions.append(item)
            return sessions

    def recover_stale_running_sessions(self, older_than_minutes: int = 2) -> int:
        cutoff = (
            datetime.now(timezone.utc) - timedelta(minutes=older_than_minutes)
        ).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE sessions
                SET status = 'stopped',
                    current_speaker = '',
                    last_error = 'Previous session worker stopped because the app restarted or became inactive.',
                    updated_at = ?
                WHERE status = 'running' AND updated_at < ?
                """,
                (self._now(), cutoff),
            )
            return cursor.rowcount

    def get_session(self, session_id: str) -> Optional[dict]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            item["configuration"] = json.loads(item["configuration"])
            item["messages"] = self.get_messages(session_id)
            return item

    def set_bookmark(self, message_id: int, bookmarked: bool) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE messages SET bookmarked = ? WHERE id = ?", (1 if bookmarked else 0, message_id)
            )

    def save_preset(self, name: str, configuration: dict) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO presets(name, configuration) VALUES (?, ?)",
                (name, json.dumps(configuration)),
            )
            return int(cursor.lastrowid)

    def list_presets(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM presets ORDER BY name").fetchall()
            return [
                {**dict(row), "configuration": json.loads(row["configuration"])}
                for row in rows
            ]

    def add_discovery(self, session_id: str, topic: str, description: str, message_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO discovery(session_id, topic, description, message_id, timestamp)
                   VALUES (?, ?, ?, ?, ?)""",
                (session_id, topic, description, message_id, self._now()),
            )

    def list_discoveries(self, session_id: str) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM discovery WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def _now() -> str:
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()
