"""OnlyOffice configuration and confirmed-save callback helpers."""
from __future__ import annotations

from pathlib import Path
from datetime import datetime
import hashlib

import httpx
from fastapi import HTTPException
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.config import get_settings
from app.orders import files as inquiry_files
from app.orders.models import InquiryEditorSession, InquiryFile, InquiryFileVersion, Order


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
            # Keep OnlyOffice's internal autosave enabled and expose its Save
            # action as a callback so the storage service receives updates
            # while the document remains open.
            "customization": {"autosave": True, "forcesave": True},
        },
    }
    config["token"] = _token(config)
    return {"document_server_url": settings.onlyoffice_url, "config": config}


def build_history_viewer_config(order: Order, attachment: InquiryFile, version: InquiryFileVersion | None, user: User) -> dict:
    """Build a read-only OnlyOffice configuration for a historical file version."""
    settings = get_settings()
    suffix = Path(attachment.original_name).suffix.lower()
    file_type = suffix.lstrip(".") or "xlsx"
    version_marker = (
        f"version-{version.id}-{version.version_no}-{version.relative_path}"
        if version is not None
        else f"legacy-{attachment.current_path or attachment.id}"
    )
    viewer_key = hashlib.sha256(
        f"history:{order.id}:{attachment.id}:{version_marker}".encode("utf-8")
    ).hexdigest()
    file_token = _token({
        "kind": "office_history_file",
        "order_id": order.id,
        "file_id": attachment.id,
        "version_id": version.id if version is not None else None,
        "user_id": user.id,
    })
    config = {
        "documentType": "cell",
        "document": {
            "fileType": file_type,
            "key": f"history-{order.id}-{viewer_key}",
            "title": attachment.original_name,
            "url": f"{settings.app_internal_url}/api/orders/{order.id}/history-view/files/{attachment.id}/office-download?token={file_token}",
            "permissions": {"edit": False, "download": True},
        },
        "editorConfig": {
            "mode": "view",
            "user": {"id": str(user.id), "name": user.display_name},
            "customization": {"autosave": False, "forcesave": False},
        },
    }
    config["token"] = _token(config)
    return {"document_server_url": settings.onlyoffice_url, "config": config}

def should_save_callback(payload: dict) -> bool:
    """Whether an OnlyOffice callback contains a document to persist."""
    return payload.get("status") in (2, 6) and bool(payload.get("url"))


async def open_editor_session(db: AsyncSession, order: Order, attachment: InquiryFile, document_key: str) -> None:
    session = await db.scalar(select(InquiryEditorSession).where(InquiryEditorSession.file_id == attachment.id))
    if session is None:
        db.add(InquiryEditorSession(
            order_id=order.id,
            file_id=attachment.id,
            document_key=document_key,
            is_open=True,
            has_unsaved_changes=False,
        ))
        return
    session.document_key = document_key
    session.is_open = True
    session.has_unsaved_changes = False
    session.last_error = None
    session.saved_at = None


async def get_editor_sessions(db: AsyncSession, order_id: int) -> list[InquiryEditorSession]:
    result = await db.execute(select(InquiryEditorSession).where(InquiryEditorSession.order_id == order_id))
    return list(result.scalars().all())


async def save_callback(
    db: AsyncSession, order: Order, attachment: InquiryFile, actor: User, payload: dict
) -> dict:
    session = await db.scalar(select(InquiryEditorSession).where(InquiryEditorSession.file_id == attachment.id))
    status = payload.get("status")
    if session is not None and status == 1:
        session.is_open = True
    if session is not None and status == 4:
        session.is_open = False
        session.has_unsaved_changes = False
        return {"error": 0}
    if status in (3, 7):
        if session is not None:
            session.last_error = "OnlyOffice 保存失败，请重新打开文件确认内容后再流转"
            session.has_unsaved_changes = True
            if status == 3:
                session.is_open = False
        return {"error": 1}
    if not should_save_callback(payload):
        return {"error": 0}
    source = payload["url"]
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(source)
        response.raise_for_status()
    await inquiry_files.save_file_version(db, order, attachment, response.content, actor, "online_confirm")
    if session is not None:
        session.has_unsaved_changes = False
        session.last_error = None
        session.saved_at = datetime.utcnow()
        if status == 2:
            session.is_open = False
    return {"error": 0}
