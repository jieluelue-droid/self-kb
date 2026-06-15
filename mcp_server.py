import asyncio
import json
import os

import httpx
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool


app = Server("self-kb")
KB_URL = os.getenv("KB_URL", "http://localhost:8000").rstrip("/")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="kb_search",
            description="搜索知识库，返回相关文档片段、实体和关系",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索问题"},
                    "limit": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="kb_upload",
            description="上传 PDF、Markdown 或文本文件到知识库",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "文档路径"}
                },
                "required": ["file_path"],
            },
        ),
        Tool(
            name="kb_list_docs",
            description="列出知识库中的所有文档",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="kb_get_doc",
            description="获取指定文档详情",
            inputSchema={
                "type": "object",
                "properties": {"doc_id": {"type": "string", "description": "文档 ID"}},
                "required": ["doc_id"],
            },
        ),
        Tool(
            name="kb_list_entities",
            description="列出知识图谱中的实体",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "default": 50},
                    "type": {"type": "string"},
                },
            },
        ),
    ]


def _text(data: object) -> list[TextContent]:
    return [TextContent(type="text", text=json.dumps(data, ensure_ascii=False, indent=2))]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        if name == "kb_search":
            response = await client.post(f"{KB_URL}/query", json=arguments)
        elif name == "kb_upload":
            with open(arguments["file_path"], "rb") as file:
                response = await client.post(
                    f"{KB_URL}/documents", files={"file": file}
                )
        elif name == "kb_list_docs":
            response = await client.get(f"{KB_URL}/documents")
        elif name == "kb_get_doc":
            response = await client.get(f"{KB_URL}/documents/{arguments['doc_id']}")
        elif name == "kb_list_entities":
            response = await client.get(f"{KB_URL}/graph/entities", params=arguments)
        else:
            raise ValueError(f"Unknown tool: {name}")
        response.raise_for_status()
        return _text(response.json())


async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
