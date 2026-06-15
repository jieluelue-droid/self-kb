from pathlib import Path
from typing import Any

from pypdf import PdfReader


def parse(file_path: str) -> dict[str, Any]:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        try:
            reader = PdfReader(str(path))
            pages = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise IOError(f"无法读取文件: {file_path}") from exc
        return {
            "text": "\n".join(pages).strip(),
            "file_type": "pdf",
            "page_count": len(reader.pages),
        }

    if suffix in {".md", ".txt"}:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:
            raise IOError(f"无法读取文件: {file_path}") from exc
        return {"text": text, "file_type": suffix[1:], "page_count": None}

    raise ValueError(f"不支持的文件格式: {suffix}")
