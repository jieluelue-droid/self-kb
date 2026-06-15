import os
from typing import Any

from dotenv import load_dotenv
from neo4j import Driver, GraphDatabase


load_dotenv()

_driver: Driver | None = None


def get_driver() -> Driver:
    global _driver
    if _driver is None:
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "kb_password")
        _driver = GraphDatabase.driver(uri, auth=(user, password))
    return _driver


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def upsert_entity(name: str, entity_type: str, doc_id: str) -> None:
    with get_driver().session() as session:
        session.run(
            """
            MERGE (e:Entity {name: $name})
            ON CREATE SET e.type = $type, e.source_docs = [$doc_id]
            ON MATCH SET
                e.type = coalesce(e.type, $type),
                e.source_docs = CASE
                    WHEN $doc_id IN coalesce(e.source_docs, [])
                    THEN e.source_docs
                    ELSE coalesce(e.source_docs, []) + $doc_id
                END
            """,
            name=name,
            type=entity_type,
            doc_id=doc_id,
        )


def upsert_relation(from_name: str, rel_type: str, to_name: str, doc_id: str) -> None:
    with get_driver().session() as session:
        session.run(
            """
            MERGE (from:Entity {name: $from_name})
            MERGE (to:Entity {name: $to_name})
            MERGE (from)-[r:RELATED {type: $rel_type}]->(to)
            SET r.source_doc_id = $doc_id
            """,
            from_name=from_name,
            rel_type=rel_type,
            to_name=to_name,
            doc_id=doc_id,
        )


def delete_by_doc_id(doc_id: str) -> None:
    with get_driver().session() as session:
        session.run(
            "MATCH ()-[r {source_doc_id: $doc_id}]-() DELETE r", doc_id=doc_id
        )
        session.run(
            """
            MATCH (e:Entity)
            WHERE $doc_id IN coalesce(e.source_docs, [])
            SET e.source_docs = [d IN coalesce(e.source_docs, []) WHERE d <> $doc_id]
            WITH e
            WHERE size(coalesce(e.source_docs, [])) = 0 AND NOT (e)--()
            DELETE e
            """,
            doc_id=doc_id,
        )


def search_entities(query: str, limit: int = 10) -> list[dict[str, Any]]:
    with get_driver().session() as session:
        result = session.run(
            """
            MATCH (e:Entity)
            WHERE toLower(e.name) CONTAINS toLower($term)
            RETURN elementId(e) AS id, e.name AS name, e.type AS type
            LIMIT $limit
            """,
            term=query,
            limit=limit,
        )
        return [dict(record) for record in result]


def get_entity_with_relations(name: str) -> dict[str, Any] | None:
    with get_driver().session() as session:
        entity = session.run(
            """
            MATCH (e:Entity {name: $name})
            RETURN elementId(e) AS id, e.name AS name, e.type AS type,
                   e.source_docs AS source_docs
            """,
            name=name,
        ).single()
        if entity is None:
            return None
        relations = session.run(
            """
            MATCH (e:Entity {name: $name})-[r]-(other:Entity)
            RETURN e.name AS from, r.type AS relation, other.name AS to
            """,
            name=name,
        )
        data = dict(entity)
        data["relations"] = [dict(record) for record in relations]
        return data


def list_entities(limit: int = 50) -> list[dict[str, Any]]:
    with get_driver().session() as session:
        result = session.run(
            """
            MATCH (e:Entity)
            RETURN elementId(e) AS id, e.name AS name, e.type AS type
            ORDER BY e.name
            LIMIT $limit
            """,
            limit=limit,
        )
        return [dict(record) for record in result]


def delete_entity(name: str) -> None:
    with get_driver().session() as session:
        session.run("MATCH (e:Entity {name: $name}) DETACH DELETE e", name=name)


def add_relation(from_name: str, rel_type: str, to_name: str) -> None:
    upsert_relation(from_name, rel_type, to_name, "manual")


async def create_entity(name: str, entity_type: str, doc_id: str) -> None:
    upsert_entity(name, entity_type, doc_id)


async def create_relation(source: str, target: str, rel_type: str) -> None:
    add_relation(source, rel_type, target)


async def query_related_entities(entity_name: str, depth: int) -> list[dict[str, Any]]:
    with get_driver().session() as session:
        result = session.run(
            f"""
            MATCH path = (e:Entity {{name: $name}})-[*1..{depth}]-(related)
            RETURN DISTINCT related.name AS name, related.type AS type
            LIMIT 20
            """,
            name=entity_name,
        )
        return [dict(record) for record in result]


async def get_all_entities(limit: int = 100) -> list[dict[str, Any]]:
    return list_entities(limit)
