import os

from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer


load_dotenv()

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        model_name = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-zh-v1.5")
        _model = SentenceTransformer(model_name)
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_model()
    embeddings = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    vectors = embeddings.tolist()
    for vector in vectors:
        if len(vector) != 768:
            raise ValueError(f"嵌入向量维度错误: {len(vector)}")
    return vectors


async def embed_texts(texts: list[str]) -> list[list[float]]:
    return embed(texts)


async def embed_text(text: str) -> list[float]:
    return embed([text])[0]
