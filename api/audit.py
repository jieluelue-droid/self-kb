from typing import Any

from fastapi import APIRouter

from storage import sqlite_db


router = APIRouter(prefix="/audit")


@router.get("")
async def list_audit(limit: int = 50, action: str | None = None) -> list[dict[str, Any]]:
    logs = sqlite_db.list_audit(limit)
    if action is not None:
        logs = [log for log in logs if log.get("action") == action]
    return logs
