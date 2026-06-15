from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from storage import neo4j_client, sqlite_db


router = APIRouter(prefix="/graph")


class RelationCreate(BaseModel):
    from_name: str
    relation: str
    to_name: str


@router.get("/entities")
async def list_entities(
    limit: int = 50, type: str | None = None
) -> list[dict[str, Any]]:
    entities = neo4j_client.list_entities(limit)
    if type is not None:
        entities = [entity for entity in entities if entity.get("type") == type]
    return entities


@router.get("/entities/{name}")
async def get_entity(name: str) -> dict[str, Any]:
    entity = neo4j_client.get_entity_with_relations(name)
    if entity is None:
        raise HTTPException(status_code=404, detail="Entity not found")
    return entity


@router.post("/relations")
async def add_relation(body: RelationCreate) -> dict[str, bool]:
    neo4j_client.add_relation(body.from_name, body.relation, body.to_name)
    sqlite_db.insert_audit(
        "add_relation", body.from_name, f"{body.relation}->{body.to_name}"
    )
    return {"created": True}


@router.delete("/entities/{name}")
async def delete_entity(name: str) -> dict[str, bool]:
    neo4j_client.delete_entity(name)
    sqlite_db.insert_audit("delete_entity", name, "")
    return {"deleted": True}
