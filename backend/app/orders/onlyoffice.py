"""OnlyOffice configuration and confirmed-save callback helpers."""
from __future__ import annotations

from pathlib import Path
import hashlib

import httpx
from fastapi import HTTPException
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.config import get_settings
from app.orders import files as inquiry_files
from app.orders.models import InquiryFile, InquiryFileVersion, Order


def _token(payload: dict) -> str:
    settings = get_settings()
    return jwt.encode(payload, settings.onlyoffice_jwt_secret, algorithm="HS256")


def verify_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().onlyoffice_jwt_secret, algorithms=["HS256"])
    except JWTError as exc:
        raise HTTPException(status_code=403, detail="在线文档令牌无效") from exc


def build_editor_config(order: Order, attachment: InquiryFile, version: InquiryFileVersion | None, user: User) -> dict:
    settings = get_settings()
    suffix = Path(attachment.original_name).suffix.lower()
    file_type = suffix.lstrip(".") or "xlsx"
    content_marker = attachment.content_hash or f"legacy-{version.version_no if version else 'current'}"
    current_key = hashlib.sha256(
        f"{order.id}:{attachment.id}:{content_marker}".encode("utf-8")
    ).hexdigest()
    file_token = _token({"kind": "office_file", "order_id": order.id, "file_id": attachment.id, "user_id": user.id})
    callback_token = _token({"kind": "office_callback", "order_id": order.id, "file_id": attachment.id, "user_id": user.id})
    config = {
        "documentType": "cell",
        "document": {
            "fileType": file_type,
            "key": f"inquiry-{order.id}-{current_key}",
            "title": attachment.original_name,
            "url": f"{settings.app_internal_url}/api/orders/{order.id}/files/{attachment.id}/office-download?token={file_token}",
            "permissions": {"edit": True, "download": True},
        },
        "editorConfig": {
            "mode": "edit",
            "callbackUrl": f"{settings.app_internal_url}/api/orders/files/{attachment.id}/onlyoffice/callback?token={callback_token}",
            "user": {"id": str(user.id), "name": user.display_name},
            "customization": {"forcesave": True},
        },
    }
    config["token"] = _token(config)
    return {"document_server_url": settings.onlyoffice_url, "config": config}


async def save_callback(
    db: AsyncSession, order: Order, attachment: InquiryFile, actor: User, payload: dict
) -> dict:
    if payload.get("status") != 6 or payload.get("forcesavetype") != 1:
        return {"error": 0}
    source = payload.get("url")
    if not source:
        return {"error": 1}
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(source)
        response.raise_for_status()
    await inquiry_files.save_file_version(db, order, attachment, response.content, actor, "online_confirm")
    return {"error": 0}
