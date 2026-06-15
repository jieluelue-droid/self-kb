import json
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()

ENTITY_TYPES = {"concept", "tool", "method", "component"}
RELATION_TYPES = {"uses", "depends_on", "implements", "part_of", "extends"}

DEFAULT_SYSTEM_PROMPT = """
你是知识库实体关系抽取器。
只从用户提供的文本中抽取明确出现或明确表达的技术实体和关系。
必须只输出合法 JSON，不要 Markdown，不要解释，不要思考过程。

输出格式固定为：
{"entities":[{"name":"...","type":"concept"}],"relations":[{"from":"...","relation":"uses","to":"..."}]}

实体 type 只能是：
concept, tool, method, component

关系 relation 只能是：
uses, depends_on, implements, part_of, extends

类型映射规则：
- 框架、数据库、服务、模型、库、命令行工具归为 tool
- 技术概念、语言、协议、格式归为 concept
- 算法、流程、做法归为 method
- 系统模块、服务模块、接口模块归为 component

如果无法确定关系，不要编造关系。
如果没有可抽取内容，返回：
{"entities":[],"relations":[]}
""".strip()


def load_system_prompt() -> str:
    prompt_path = os.getenv(
        "ENTITY_EXTRACTION_PROMPT_PATH",
        str(Path("prompts") / "entity_extraction_prompt.txt"),
    )
    try:
        return Path(prompt_path).read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_SYSTEM_PROMPT


def _empty_result() -> dict[str, list[dict[str, Any]]]:
    return {"entities": [], "relations": []}


def _strip_code_fence(content: str) -> str:
    content = content.strip()
    if not content.startswith("```"):
        return content
    return "\n".join(
        line for line in content.splitlines() if not line.strip().startswith("```")
    ).strip()


def _parse_json(content: str) -> dict[str, list[dict[str, Any]]]:
    data = json.loads(_strip_code_fence(content))
    entities = [
        {"name": entity["name"], "type": entity.get("type", "concept").lower()}
        for entity in data.get("entities", [])
        if entity.get("name")
        and entity.get("type", "concept").lower() in ENTITY_TYPES
    ]
    relations = [
        {
            "from": relation["from"],
            "relation": relation["relation"].lower(),
            "to": relation["to"],
        }
        for relation in data.get("relations", [])
        if relation.get("from")
        and relation.get("relation", "").lower() in RELATION_TYPES
        and relation.get("to")
    ]
    return {
        "entities": entities,
        "relations": relations,
    }


async def extract(text: str) -> dict[str, list[dict[str, Any]]]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("LLM_MODEL", "qwen3.5:4b")
    system_prompt = load_system_prompt()
    payload = {
        "model": model,
        "think": False,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"/no_think\n{text}"},
        ],
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        for _ in range(2):
            try:
                response = await client.post(f"{base_url}/api/chat", json=payload)
                response.raise_for_status()
                content = response.json().get("message", {}).get("content", "")
                return _parse_json(content)
            except Exception:
                continue
    return _empty_result()
