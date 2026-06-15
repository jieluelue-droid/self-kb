import asyncio
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from api.audit import router as audit_router
from api.documents import router as documents_router
from api.graph import router as graph_router
from api.query import router as query_router
from ingestion.pipeline import process_document_id
from storage.qdrant_client import ensure_collection
from storage.sqlite_db import init_db


load_dotenv()

ingestion_queue: asyncio.Queue[str] = asyncio.Queue()


async def ingestion_worker() -> None:
    while True:
        doc_id = await ingestion_queue.get()
        try:
            await process_document_id(doc_id)
        except Exception:
            pass
        finally:
            ingestion_queue.task_done()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    ensure_collection()
    worker = asyncio.create_task(ingestion_worker())
    try:
        yield
    finally:
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Personal Knowledge Base", lifespan=lifespan)

app.include_router(documents_router)
app.include_router(query_router)
app.include_router(graph_router)
app.include_router(audit_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"status": "running"}
