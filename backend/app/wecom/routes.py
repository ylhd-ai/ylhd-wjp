"""Public Enterprise WeChat callback endpoint."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import get_db
from app.wecom.client import WeComClient
from app.wecom.crypto import decrypt, encrypt, signature, verify_signature
from app.wecom import service


router = APIRouter(prefix="/api/wecom", tags=["企业微信通讯录"])


def _xml_value(root: ET.Element, key: str) -> str:
    return (root.findtext(key) or "").strip()


def _parse_event(xml_text: str) -> dict[str, str]:
    root = ET.fromstring(xml_text)
    return {
        "event": _xml_value(root, "Event"),
        "change_type": _xml_value(root, "ChangeType"),
        "userid": _xml_value(root, "UserID"),
        "from_user": _xml_value(root, "FromUserName"),
        "create_time": _xml_value(root, "CreateTime"),
    }


def _ack(message: str, timestamp: str, nonce: str) -> Response:
    settings = get_settings()
    if settings.wecom_callback_token and settings.wecom_encoding_aes_key:
        encrypted = encrypt(message, settings.wecom_encoding_aes_key, settings.wecom_corpid)
        signature_value = signature(settings.wecom_callback_token, timestamp, nonce, encrypted)
        body = f"<xml><Encrypt><![CDATA[{encrypted}]]></Encrypt><MsgSignature><![CDATA[{signature_value}]]></MsgSignature><TimeStamp>{timestamp}</TimeStamp><Nonce><![CDATA[{nonce}]]></Nonce></xml>"
        return Response(content=body, media_type="application/xml")
    return Response(content=message, media_type="text/plain")


@router.get("/callback")
async def verify_callback(
    msg_signature: str = Query(default=""),
    timestamp: str = Query(default=""),
    nonce: str = Query(default=""),
    echostr: str = Query(default=""),
):
    settings = get_settings()
    if settings.wecom_callback_token and settings.wecom_encoding_aes_key:
        if not verify_signature(settings.wecom_callback_token, timestamp, nonce, echostr, msg_signature):
            raise HTTPException(status_code=403, detail="企微回调签名校验失败")
        try:
            return Response(content=decrypt(echostr, settings.wecom_encoding_aes_key, settings.wecom_corpid), media_type="text/plain")
        except ValueError as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
    return Response(content=echostr, media_type="text/plain")


@router.post("/callback")
async def receive_callback(
    request: Request,
    msg_signature: str = Query(default=""),
    timestamp: str = Query(default=""),
    nonce: str = Query(default=""),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    raw = await request.body()
    xml_text = raw.decode("utf-8")
    root = ET.fromstring(xml_text)
    encrypted = _xml_value(root, "Encrypt")
    if encrypted:
        if not settings.wecom_callback_token or not settings.wecom_encoding_aes_key:
            raise HTTPException(status_code=503, detail="企微回调加密参数未配置")
        if not verify_signature(settings.wecom_callback_token, timestamp, nonce, encrypted, msg_signature):
            raise HTTPException(status_code=403, detail="企微回调签名校验失败")
        try:
            xml_text = decrypt(encrypted, settings.wecom_encoding_aes_key, settings.wecom_corpid)
        except ValueError as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
    event = _parse_event(xml_text)
    event_type = event["change_type"] or event["event"] or "unknown"
    event_id = ":".join([event["create_time"], event["userid"], event_type, nonce])
    if await service.record_event(db, event_id=event_id, event_type=event_type, userid=event["userid"] or None, payload=event):
        try:
            if event_type == "delete_user" and event["userid"]:
                await service.mark_departed(db, event["userid"])
            elif event_type in {"create_user", "update_user"} and event["userid"]:
                async with WeComClient() as client:
                    payload = await client.get_user(event["userid"])
                await service.sync_users(db, [payload], full_sync=False)
            await service.update_event_status(db, event_id, status="processed")
        except Exception as error:  # callback must be acknowledged; the status page exposes the failure.
            await service.update_event_status(db, event_id, status="failed", error_message=str(error))
    return _ack("success", timestamp, nonce)
