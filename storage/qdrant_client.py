import os
from typing import Any

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models


load_dotenv()

COLLECTION_NAME = "kb_chunks"
VECTOR_DIM = 768

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        url = os.getenv("QDRANT_URL")
        if url:
            _client = QdrantClient(url=url)
        else:
            host = os.getenv("QDRANT_HOST", "localhost")
            port = int(os.getenv("QDRANT_PORT", "6333"))
            _client = QdrantClient(host=host, port=port)
    return _client


def ensure_collection() -> None:
    client = get_client()
    if client.collection_exists(COLLECTION_NAME):
        return
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(
            size=VECTOR_DIM,
            distance=models.Distance.COSINE,
        ),
    )


async def init_collection() -> None:
    ensure_collection()


def upsert_chunks(chunks: list[dict[str, Any]]) -> None:
    if not chunks:
        return
    points = [
        models.PointStruct(
            id=chunk["id"],
            vector=chunk["vector"],
            payload={
                "doc_id": chunk["payload"]["doc_id"]
                if "payload" in chunk
                else chunk["doc_id"],
                "text": chunk["payload"]["text"] if "payload" in chunk else chunk["text"],
                "chunk_index": chunk["payload"].get("chunk_index")
                if "payload" in chunk
                else chunk.get("chunk_index"),
            },
        )
        for chunk in chunks
    ]
    get_client().upsert(collection_name=COLLECTION_NAME, points=points)


async def upsert_chunks_async(chunks: list[dict[str, Any]]) -> None:
    upsert_chunks(chunks)


def delete_by_doc_id(doc_id: str) -> None:
    get_client().delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="doc_id", match=models.MatchValue(value=doc_id)
                    )
                ]
            )
        ),
    )


def search(vector: list[float], limit: int = 5) -> list[dict[str, Any]]:
    results = get_client().search(
        collection_name=COLLECTION_NAME,
        query_vector=vector,
        limit=limit,
    )
    items: list[dict[str, Any]] = []
    for result in results:
        payload = result.payload or {}
        items.append(
            {
                "text": payload.get("text", ""),
                "score": result.score,
                "doc_id": payload.get("doc_id", ""),
                "chunk_index": payload.get("chunk_index"),
            }
        )
    return items


async def search_similar(vector: list[float], limit: int) -> list[dict[str, Any]]:
    return search(vector, limit)
