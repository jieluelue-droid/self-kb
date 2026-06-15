import os
from pathlib import Path
from typing import Any

import aiofiles
from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from storage import neo4j_client, qdrant_client, sqlite_db


router = APIRouter(prefix="/documents")


class DocumentUpdate(BaseModel):
    filename: str | None = None


async def enqueue_document(doc_id: str) -> None:
    from main import ingestion_queue

    await ingestion_queue.put(doc_id)


def _file_type(filename: str) -> str:
    suffix = Path(filename).suffix.lower().lstrip(".")
    if suffix not in {"pdf", "md", "txt"}:
        raise HTTPException(status_code=400, detail=f"不支持的文件格式: {suffix}")
    return suffix


def _docs_dir() -> str:
    return os.getenv("DOCS_DIR", "./docs")


@router.post("")
async def add_document(file: UploadFile) -> dict[str, str]:
    filename = file.filename or "uploaded"
    file_type = _file_type(filename)
    doc_id = sqlite_db.insert_document(
        {"filename": filename, "file_type": file_type, "status": "pending"}
    )
    docs_dir = _docs_dir()
    os.makedirs(docs_dir, exist_ok=True)
    file_path = str(Path(docs_dir) / f"{doc_id}_{filename}")

    async with aiofiles.open(file_path, "wb") as output:
        while content := await file.read(1024 * 1024):
            await output.write(content)

    sqlite_db.update_document_file_path(doc_id, file_path)
    sqlite_db.insert_audit("add_document", doc_id, filename)
    await enqueue_document(doc_id)
    return {"doc_id": doc_id, "filename": filename, "status": "pending"}


@router.get("")
async def list_documents() -> list[dict[str, Any]]:
    return sqlite_db.list_documents()


@router.get("/{doc_id}")
async def get_document(doc_id: str) -> dict[str, Any]:
    document = sqlite_db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.get("/{doc_id}/status")
async def get_document_status(doc_id: str) -> dict[str, Any]:
    status = sqlite_db.get_document_status(doc_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return status


@router.delete("/{doc_id}")
async def delete_document(doc_id: str) -> dict[str, bool | str | list[str]]:
    document = sqlite_db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    errors: list[str] = []
    for action in (
        lambda: qdrant_client.delete_by_doc_id(doc_id),
        lambda: neo4j_client.delete_by_doc_id(doc_id),
    ):
        try:
            action()
        except Exception as exc:
            errors.append(str(exc))

    try:
        if document.get("file_path") and os.path.exists(document["file_path"]):
            os.remove(document["file_path"])
    except Exception as exc:
        errors.append(str(exc))

    sqlite_db.delete_document(doc_id)
    sqlite_db.insert_audit("delete_document", doc_id, "; ".join(errors))
    return {"doc_id": doc_id, "deleted": True, "errors": errors}


@router.patch("/{doc_id}")
async def update_document(doc_id: str, body: DocumentUpdate) -> dict[str, Any]:
    try:
        document = sqlite_db.update_document(
            doc_id, body.model_dump(exclude_none=True)
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Document not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return document
