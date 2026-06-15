import uuid

from ingestion.chunker import chunk
from ingestion.embedder import embed
from ingestion.extractor import extract
from ingestion.parser import parse
from storage import neo4j_client, qdrant_client, sqlite_db


async def process_document_id(doc_id: str) -> None:
    document = sqlite_db.get_document(doc_id)
    if document is None:
        raise ValueError(f"文档不存在: {doc_id}")

    try:
        sqlite_db.update_document_status(doc_id, "pending")
        sqlite_db.upsert_task_progress(doc_id, "parsing", 10, None)
        parsed = parse(document["file_path"])

        sqlite_db.upsert_task_progress(doc_id, "chunking", 30, None)
        chunks = chunk(parsed["text"])

        sqlite_db.upsert_task_progress(doc_id, "embedding", 50, None)
        vectors = embed([item["text"] for item in chunks])
        qdrant_client.upsert_chunks(
            [
                {
                    "id": str(uuid.uuid4()),
                    "vector": vector,
                    "payload": {
                        "doc_id": doc_id,
                        "text": item["text"],
                        "chunk_index": item["chunk_index"],
                    },
                }
                for item, vector in zip(chunks, vectors)
            ]
        )

        sqlite_db.upsert_task_progress(doc_id, "extracting", 70, None)
        for item in chunks:
            result = await extract(str(item["text"]))
            for entity in result["entities"]:
                neo4j_client.upsert_entity(
                    entity["name"], entity.get("type", "concept"), doc_id
                )
            for relation in result["relations"]:
                neo4j_client.upsert_relation(
                    relation["from"], relation["relation"], relation["to"], doc_id
                )

        sqlite_db.update_document_status(doc_id, "completed")
        sqlite_db.upsert_task_progress(doc_id, "extracting", 100, None)
    except Exception as exc:
        sqlite_db.update_document_status(doc_id, "failed")
        sqlite_db.upsert_task_progress(doc_id, "failed", 0, str(exc))
        raise


async def process_document(file_path: str, filename: str) -> str:
    parsed = parse(file_path)
    doc_id = sqlite_db.insert_document(
        {
            "filename": filename,
            "file_type": parsed["file_type"],
            "status": "pending",
            "file_path": file_path,
        }
    )
    await process_document_id(doc_id)
    return doc_id
