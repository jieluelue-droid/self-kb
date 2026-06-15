from typing import Any

from storage import sqlite_db


def init_db() -> None:
    sqlite_db.init_db()


def insert_document(*args: Any, **kwargs: Any) -> str | None:
    if args and isinstance(args[0], dict):
        return sqlite_db.insert_document(args[0])
    if len(args) >= 2:
        sqlite_db.insert_document({"id": args[0], "filename": args[1]})
        return None
    if "doc" in kwargs:
        return sqlite_db.insert_document(kwargs["doc"])
    raise TypeError("insert_document expects a document dict or doc_id, filename")


def update_chunk_count(doc_id: str, count: int) -> None:
    sqlite_db.upsert_task_progress(doc_id, "embedding", 50, None)


def get_all_documents() -> list[dict[str, Any]]:
    return sqlite_db.list_documents()


def get_document(doc_id: str) -> dict[str, Any] | None:
    return sqlite_db.get_document(doc_id)


def delete_document(doc_id: str) -> None:
    sqlite_db.delete_document(doc_id)
