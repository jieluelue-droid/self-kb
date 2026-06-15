import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from collections.abc import Iterator
from typing import Any

from storage.sqlite_schema import MIGRATE_LEGACY_DOCUMENTS_SQL, SCHEMA_SQL


def _db_path() -> str:
    return os.getenv("DB_PATH", "./data/kb.db")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = _db_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


def init_db() -> None:
    with _connect() as conn:
        existing_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(documents)")
        }
        if existing_columns and "id" not in existing_columns:
            conn.execute("ALTER TABLE documents RENAME TO documents_legacy")
        conn.executescript(SCHEMA_SQL)
        legacy_exists = conn.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = 'documents_legacy'
            """
        ).fetchone()
        if legacy_exists:
            conn.execute(MIGRATE_LEGACY_DOCUMENTS_SQL)
            conn.execute("DROP TABLE documents_legacy")


def insert_document(doc: dict[str, Any]) -> str:
    doc_id = str(doc.get("id") or uuid.uuid4())
    now = _now()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, filename, file_type, status, file_path, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                doc["filename"],
                doc.get("file_type"),
                doc.get("status", "pending"),
                doc.get("file_path"),
                doc.get("created_at", now),
                doc.get("updated_at", now),
            ),
        )
    return doc_id


def get_document(doc_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return _row_to_dict(row)


def list_documents() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM documents ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def update_document_status(doc_id: str, status: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE documents SET status = ?, updated_at = ? WHERE id = ?",
            (status, _now(), doc_id),
        )


def update_document_file_path(doc_id: str, file_path: str) -> None:
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE documents SET file_path = ?, updated_at = ? WHERE id = ?",
            (file_path, _now(), doc_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(doc_id)


def update_document(doc_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    allowed = {"filename"}
    invalid = set(changes) - allowed
    if invalid:
        raise ValueError(f"不允许更新字段: {', '.join(sorted(invalid))}")
    if not changes:
        doc = get_document(doc_id)
        if doc is None:
            raise KeyError(doc_id)
        return doc
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE documents SET filename = ?, updated_at = ? WHERE id = ?",
            (changes["filename"], _now(), doc_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(doc_id)
    updated = get_document(doc_id)
    if updated is None:
        raise KeyError(doc_id)
    return updated


def delete_document(doc_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM ingestion_tasks WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))


def upsert_task_progress(
    doc_id: str, step: str, progress: int, error: str | None
) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO ingestion_tasks (doc_id, step, progress, error)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                step = excluded.step,
                progress = excluded.progress,
                error = excluded.error
            """,
            (doc_id, step, progress, error),
        )


def get_document_status(doc_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT
                d.id AS doc_id,
                d.status AS status,
                t.step AS step,
                COALESCE(t.progress, 0) AS progress,
                t.error AS error
            FROM documents d
            LEFT JOIN ingestion_tasks t ON t.doc_id = d.id
            WHERE d.id = ?
            """,
            (doc_id,),
        ).fetchone()
    return _row_to_dict(row)


def insert_audit(action: str, target_id: str, detail: str) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO audit_log (action, target_id, detail, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (action, target_id, detail, _now()),
        )


def list_audit(limit: int = 50) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
