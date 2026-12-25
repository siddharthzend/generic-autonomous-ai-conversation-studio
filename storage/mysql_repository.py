from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pymysql
import pymysql.cursors

from config.settings import Settings


class MySQLRepositoryError(RuntimeError):
    pass


class UserInputRepository:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.mysql_host
            and self.settings.mysql_user
            and self.settings.mysql_password
        )

    def initialize(self) -> None:
        if not self.enabled:
            raise MySQLRepositoryError(
                "MySQL configuration is missing. Set MYSQL_HOST, MYSQL_DATABASE, "
                "MYSQL_USER, and MYSQL_PASSWORD."
            )
        with self._connect(database="") as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS "
                    f"`{self.settings.mysql_database}` "
                    f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS user_inputs (
                        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                        session_id VARCHAR(36) NOT NULL,
                        discussion_mode VARCHAR(32) NOT NULL,
                        discussion_style VARCHAR(64) NOT NULL,
                        topic TEXT,
                        opening_question TEXT,
                        objective TEXT,
                        scenario TEXT,
                        additional_instructions TEXT,
                        document_name VARCHAR(512),
                        document_mime VARCHAR(128),
                        original_document LONGBLOB NULL,
                        revised_document_text LONGTEXT NULL,
                        expert_advice TEXT,
                        revised_document LONGBLOB NULL,
                        agent_a JSON NULL,
                        agent_b JSON NULL,
                        created_at DATETIME(6) NOT NULL,
                        PRIMARY KEY (id),
                        INDEX idx_user_inputs_session (session_id),
                        INDEX idx_user_inputs_created (created_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    COLLATE=utf8mb4_unicode_ci
                    """
                )

                cursor.execute("SHOW COLUMNS FROM user_inputs")
                columns = {row["Field"] for row in cursor.fetchall()}
                additions = {
                    "document_mime": "VARCHAR(128)",
                    "original_document": "LONGBLOB NULL",
                    "revised_document_text": "LONGTEXT NULL",
                    "expert_advice": "TEXT",
                    "revised_document": "LONGBLOB NULL",
                }
                for name, definition in additions.items():
                    if name not in columns:
                        cursor.execute(
                            f"ALTER TABLE user_inputs ADD COLUMN {name} {definition}"
                        )

    def save(
        self,
        session_id: str,
        discussion_mode: str,
        conversation: Any,
        agent_a: Any,
        agent_b: Any,
        document_bytes: bytes | None = None,
        document_mime: str = "",
        document_name: str = "",
    ) -> int:
        if not self.enabled:
            raise MySQLRepositoryError("MySQL is not configured.")
        if not hasattr(conversation, "model_dump"):
            raise MySQLRepositoryError("Invalid conversation configuration.")

        data = conversation.model_dump()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO user_inputs (
                        session_id, discussion_mode, discussion_style,
                        topic, opening_question, objective, scenario,
                        additional_instructions, document_name,
                        agent_a, agent_b, document_mime,
                        original_document, created_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        CAST(%s AS JSON), CAST(%s AS JSON),
                        %s, %s, %s
                    )
                    """,
                    (
                        session_id,
                        discussion_mode,
                        data.get("discussion_style", ""),
                        data.get("topic", ""),
                        data.get("opening_question", ""),
                        data.get("objective", ""),
                        data.get("scenario", ""),
                        data.get("additional_instructions", ""),
                        document_name or data.get("document_name", ""),
                        json.dumps(
                            agent_a.model_dump(),
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            agent_b.model_dump(),
                            ensure_ascii=False,
                        ),
                        document_mime,
                        document_bytes,
                        now,
                    ),
                )
                input_id = int(cursor.lastrowid)
            connection.commit()
            return input_id

    def update_final_output(
        self,
        session_id: str,
        revised_document_text: str,
        expert_advice: str,
        revised_document: bytes | None = None,
    ) -> None:
        if not self.enabled:
            return
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE user_inputs
                    SET revised_document_text = %s,
                        expert_advice = %s,
                        revised_document = %s
                    WHERE session_id = %s
                    """,
                    (
                        revised_document_text,
                        expert_advice,
                        revised_document,
                        session_id,
                    ),
                )
            connection.commit()

    def list_entries(self) -> list[dict]:
        if not self.enabled:
            return []
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, session_id, discussion_mode, discussion_style,
                           topic, opening_question, objective, scenario,
                           additional_instructions, document_name, document_mime,
                           revised_document_text, expert_advice, created_at
                    FROM user_inputs
                    ORDER BY created_at DESC
                    LIMIT 500
                    """
                )
                return [dict(row) for row in cursor.fetchall()]

    def get_document(
        self,
        session_id: str,
        revised: bool = False,
    ) -> dict | None:
        if not self.enabled:
            return None
        column = "revised_document" if revised else "original_document"
        name_column = "'revised-document.docx'" if revised else "document_name"
        mime_expression = (
            "'application/vnd.openxmlformats-officedocument.wordprocessingml.document'"
            if revised
            else "document_mime"
        )
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT {column} AS data, {name_column} AS name,
                           {mime_expression} AS mime
                    FROM user_inputs
                    WHERE session_id = %s
                    """,
                    (session_id,),
                )
                row = cursor.fetchone()
                if not row or not row["data"]:
                    return None
                return dict(row)

    def _connect(self, database: str | None = None):
        try:
            return pymysql.connect(
                host=self.settings.mysql_host,
                port=self.settings.mysql_port,
                user=self.settings.mysql_user,
                password=self.settings.mysql_password,
                database=(
                    self.settings.mysql_database
                    if database is None
                    else database or None
                ),
                charset="utf8mb4",
                autocommit=True,
                connect_timeout=5,
                read_timeout=10,
                write_timeout=10,
                cursorclass=pymysql.cursors.DictCursor,
            )
        except pymysql.MySQLError as exc:
            raise MySQLRepositoryError(f"Unable to connect to MySQL: {exc}") from exc
