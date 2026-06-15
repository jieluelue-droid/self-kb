import re
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ingestion.embedder import embed
from storage import neo4j_client, qdrant_client, sqlite_db


router = APIRouter(prefix="/query")


class QueryRequest(BaseModel):
    query: str
    limit: int = 5


def _keywords(chunks: list[dict[str, Any]]) -> list[str]:
    text = " ".join(str(chunk.get("text", "")) for chunk in chunks)
    words = re.findall(r"[\u4e00-\u9fffA-Za-z0-9_]{3,}", text)
    seen: set[str] = set()
    result: list[str] = []
    for word in words:
        if word not in seen:
            seen.add(word)
            result.append(word)
    return result[:5]


@router.post("")
async def query_kb(request: QueryRequest) -> dict[str, Any]:
    vector = embed([request.query])[0]
    chunks = qdrant_client.search(vector, request.limit)

    entities: list[dict[str, Any]] = []
    for keyword in _keywords(chunks):
        entities.extend(neo4j_client.search_entities(keyword, limit=5))

    relations: list[dict[str, Any]] = []
    for entity in entities[:5]:
        detail = neo4j_client.get_entity_with_relations(entity["name"])
        if detail:
            relations.extend(detail.get("relations", []))

    sqlite_db.insert_audit("query", request.query, f"limit={request.limit}")
    return {
        "query": request.query,
        "chunks": chunks,
        "entities": entities[:10],
        "relations": relations[:20],
    }
