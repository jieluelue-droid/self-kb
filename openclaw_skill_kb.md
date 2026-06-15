---
name: kb_query
description: 查询个人技术知识库，获取文档中存储的技术信息、概念解释和相关关系
triggers:
  - 当用户询问技术概念、工具、方法时
  - 当用户提问知识库里有没有某个内容时
  - 当用户需要查阅已入库的文档内容时
---

调用本地知识库查询接口：

POST http://localhost:8000/query
Content-Type: application/json
Body: {"query": "<用户问题>", "limit": 5}

将响应中 chunks 字段的文本作为上下文，结合 entities 和 relations 字段中的知识图谱信息回答用户问题。
如果 chunks 为空，告知用户知识库中暂无相关内容。
