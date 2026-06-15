import importlib
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient


class SQLiteContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "kb.db")
        os.environ["DB_PATH"] = self.db_path

        import storage.sqlite_db as sqlite_db

        self.db = importlib.reload(sqlite_db)
        self.db.init_db()

    def tearDown(self) -> None:
        self.tmpdir.cleanup()
        os.environ.pop("DB_PATH", None)

    def test_schema_and_document_lifecycle(self) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        self.assertTrue({"documents", "ingestion_tasks", "audit_log"} <= tables)

        doc_id = self.db.insert_document(
            {"filename": "note.md", "file_type": "md", "status": "pending"}
        )
        self.assertIsInstance(doc_id, str)
        self.assertEqual(self.db.get_document(doc_id)["status"], "pending")

        self.db.update_document_status(doc_id, "completed")
        self.assertEqual(self.db.get_document(doc_id)["status"], "completed")

        self.db.upsert_task_progress(doc_id, "embedding", 50, None)
        self.db.upsert_task_progress(doc_id, "extracting", 70, "retry")
        status = self.db.get_document_status(doc_id)
        self.assertEqual(status["step"], "extracting")
        self.assertEqual(status["progress"], 70)
        self.assertEqual(status["error"], "retry")

        self.db.insert_audit("add_document", doc_id, "note.md")
        audit = self.db.list_audit()
        self.assertEqual(audit[0]["action"], "add_document")

        updated = self.db.update_document(doc_id, {"filename": "renamed.md"})
        self.assertEqual(updated["filename"], "renamed.md")

        self.db.delete_document(doc_id)
        self.assertIsNone(self.db.get_document(doc_id))


class IngestionContractTests(unittest.TestCase):
    def test_parse_text_formats_and_rejects_unknown(self) -> None:
        from ingestion.parser import parse

        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "a.md"
            txt_path = Path(tmp) / "b.txt"
            bad_path = Path(tmp) / "c.docx"
            md_path.write_text("# 标题\n内容", encoding="utf-8")
            txt_path.write_text("纯文本", encoding="utf-8")
            bad_path.write_text("bad", encoding="utf-8")

            self.assertEqual(parse(str(md_path))["file_type"], "md")
            self.assertEqual(parse(str(txt_path))["text"], "纯文本")
            with self.assertRaises(ValueError):
                parse(str(bad_path))

    def test_chunk_preserves_sentence_boundaries_and_metadata(self) -> None:
        from ingestion.chunker import chunk

        chunks = chunk("第一句。第二句很长。第三句。", chunk_size=10, overlap=2)
        self.assertGreaterEqual(len(chunks), 2)
        self.assertEqual([c["chunk_index"] for c in chunks], list(range(len(chunks))))
        self.assertTrue(all("text" in c and "char_start" in c for c in chunks))
        self.assertTrue(all(c["text"].endswith(("。", "！", "？")) for c in chunks))
        self.assertEqual(chunk(""), [])

    def test_extractor_loads_prompt_from_txt_file(self) -> None:
        import ingestion.extractor as extractor

        with tempfile.TemporaryDirectory() as tmp:
            prompt_path = Path(tmp) / "prompt.txt"
            prompt_path.write_text("custom prompt", encoding="utf-8")

            with patch.dict(os.environ, {"ENTITY_EXTRACTION_PROMPT_PATH": str(prompt_path)}):
                self.assertEqual(extractor.load_system_prompt(), "custom prompt")

    def test_extractor_falls_back_when_prompt_file_is_missing(self) -> None:
        import ingestion.extractor as extractor

        with patch.dict(
            os.environ,
            {"ENTITY_EXTRACTION_PROMPT_PATH": str(Path("missing") / "prompt.txt")},
        ):
            prompt = extractor.load_system_prompt()

        self.assertIn("只输出合法 JSON", prompt)
        self.assertIn("concept", prompt)


class ApiContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        os.environ["DB_PATH"] = str(Path(self.tmpdir.name) / "kb.db")
        os.environ["DOCS_DIR"] = str(Path(self.tmpdir.name) / "docs")

        import storage.sqlite_db as sqlite_db

        self.db = importlib.reload(sqlite_db)
        self.db.init_db()

        import main

        self.main = importlib.reload(main)
        self.client = TestClient(self.main.app)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()
        os.environ.pop("DB_PATH", None)
        os.environ.pop("DOCS_DIR", None)

    def test_document_routes_match_contract(self) -> None:
        with patch("api.documents.enqueue_document", new=AsyncMock()) as enqueue:
            response = self.client.post(
                "/documents",
                files={"file": ("note.txt", b"hello", "text/plain")},
            )
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["filename"], "note.txt")
        self.assertEqual(data["status"], "pending")
        self.assertTrue(data["doc_id"])
        enqueue.assert_awaited_once()

        doc_id = data["doc_id"]
        self.assertEqual(self.client.get(f"/documents/{doc_id}").status_code, 200)
        status = self.client.get(f"/documents/{doc_id}/status").json()
        self.assertEqual(status["doc_id"], doc_id)
        self.assertEqual(status["status"], "pending")

        renamed = self.client.patch(
            f"/documents/{doc_id}", json={"filename": "renamed.txt"}
        )
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.json()["filename"], "renamed.txt")

    def test_graph_audit_and_query_routes_match_contract(self) -> None:
        with patch("api.graph.neo4j_client.list_entities", return_value=[]):
            self.assertEqual(self.client.get("/graph/entities").status_code, 200)

        with patch("api.query.embed", return_value=[[0.1] * 768]), patch(
            "api.query.qdrant_client.search", return_value=[]
        ), patch("api.query.neo4j_client.search_entities", return_value=[]):
            response = self.client.post("/query", json={"query": "FastAPI"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["query"], "FastAPI")

        audit = self.client.get("/audit")
        self.assertEqual(audit.status_code, 200)
        self.assertIsInstance(audit.json(), list)


class ExternalArtifactsTests(unittest.TestCase):
    def test_declared_artifacts_exist_and_are_valid(self) -> None:
        self.assertTrue(Path("docker-compose.yml").exists())
        self.assertTrue(Path("openclaw_skill_kb.md").exists())
        self.assertTrue(Path("prompts/entity_extraction_prompt.txt").exists())

        tools = json.loads(Path("hermes_tools.json").read_text(encoding="utf-8"))
        self.assertEqual(tools["base_url"], "http://localhost:8000")
        names = [tool["function"]["name"] for tool in tools["tools"]]
        self.assertEqual(
            names,
            [
                "kb_query",
                "kb_add_document",
                "kb_delete_document",
                "kb_list_documents",
                "kb_get_document_status",
                "kb_list_entities",
                "kb_add_relation",
                "kb_get_entity",
                "kb_delete_entity",
                "kb_audit_log",
            ],
        )
        add_doc = tools["tools"][1]["function"]["parameters"]
        self.assertEqual(add_doc["required"], ["file_path"])
        self.assertIn("file_path", add_doc["properties"])


if __name__ == "__main__":
    unittest.main()
