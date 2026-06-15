from ingestion.extractor import extract


async def extract_entities(text: str) -> dict:
    result = await extract(text)
    return {
        "entities": result["entities"],
        "relations": [
            {
                "source": rel.get("from"),
                "target": rel.get("to"),
                "type": rel.get("relation"),
            }
            for rel in result["relations"]
        ],
    }
