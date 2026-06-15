# 契约对齐报告

本项目已按 `个人知识库-任务拆分.md` 对齐核心接口契约：

- SQLite 使用 `storage/sqlite_db.py`，包含 `documents`、`ingestion_tasks`、`audit_log` 三张表。
- Qdrant 使用 `kb_chunks` collection，向量维度 768，距离函数 Cosine。
- Neo4j 客户端提供实体和关系的增删查，以及按文档删除。
- 入库模块提供 `parser.py`、`chunker.py`、`embedder.py`、`extractor.py` 和后台流水线。
- FastAPI 注册 `/documents`、`/query`、`/graph`、`/audit` 路由。
- 已补充 `docker-compose.yml`、`hermes_tools.json`、`openclaw_skill_kb.md`。

验证命令：

```bash
python -m unittest discover -s tests -v
python -m compileall -q api ingestion storage main.py mcp_server.py tests test_api.py
```

远程 Ollama、Qdrant、Neo4j 的可用性仍取决于 `.env` 中配置的服务状态。
