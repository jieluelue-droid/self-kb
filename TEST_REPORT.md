# 测试报告

当前契约测试位于 `tests/test_contract.py`，覆盖：

- SQLite schema 和文档生命周期。
- `.md` / `.txt` 解析和未知格式拒绝。
- 中文句子边界分块。
- `/documents`、`/query`、`/graph/entities`、`/audit` API 契约。
- `docker-compose.yml`、`hermes_tools.json`、`openclaw_skill_kb.md` 外部集成文件。

已通过：

```bash
python -m unittest discover -s tests -v
python -m compileall -q api ingestion storage main.py mcp_server.py tests test_api.py
```

远程模型服务不可用时，实体抽取会返回空实体和空关系，不会中断入库。
