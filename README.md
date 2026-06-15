# 个人知识库系统

FastAPI + SQLite + Qdrant + Neo4j 的个人技术知识库。支持文档上传、后台入库、语义检索、知识图谱实体关系管理和审计日志。

## 运行

```bash
uv pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

外部服务默认从 `.env` 读取：

- `DB_PATH`，默认 `./data/kb.db`
- `QDRANT_URL` 或 `QDRANT_HOST` / `QDRANT_PORT`
- `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD`
- `OLLAMA_BASE_URL` / `LLM_MODEL`
- `EMBEDDING_MODEL`

## API

文档管理：

- `POST /documents`，multipart 字段 `file`
- `GET /documents`
- `GET /documents/{doc_id}`
- `GET /documents/{doc_id}/status`
- `PATCH /documents/{doc_id}`，body: `{"filename": "..."}`
- `DELETE /documents/{doc_id}`

查询：

- `POST /query`，body: `{"query": "问题", "limit": 5}`

图谱：

- `GET /graph/entities?limit=50&type=tool`
- `GET /graph/entities/{name}`
- `POST /graph/relations`
- `DELETE /graph/entities/{name}`

审计：

- `GET /audit?limit=50&action=query`

## 测试

```bash
python -m unittest discover -s tests -v
python -m compileall -q api ingestion storage main.py mcp_server.py tests
```
