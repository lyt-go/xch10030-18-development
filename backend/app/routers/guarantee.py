"""馆际保证清单签发档查询：按签发档号查回已确认交接与当时保额。

路由注册在通用资源路由之前，避免 /api/guarantee_list/issuances
被 /api/{module}/{entry_id} 抢占。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.store import store

router = APIRouter(prefix="/api/guarantee_list", tags=["馆际保证清单签发档"])


@router.get("/issuances")
def list_issuances() -> dict[str, Any]:
    """签发档列表：每次签出清单都会归档一份签发快照。"""
    items = store.list_issuances()
    return {"items": items, "total": len(items)}


@router.get("/issuance/{file_no}")
def get_issuance(file_no: str) -> dict[str, Any]:
    """按签发档号查回签发快照（含已确认交接与当时保额）。"""
    payload = store.find_issuance(file_no)
    if payload is None:
        raise HTTPException(status_code=404, detail=f"签发档 {file_no} 不存在")
    return payload
