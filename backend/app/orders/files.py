"""Safe filesystem storage for inquiry attachments and archive snapshots."""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.orders.models import InquiryFile, InquiryFileEvent, InquiryFileVersion, Order, OrderArchive
from app.auth.models import User

ALLOWED_SUFFIXES = {".xlsx", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".zip"}
INQUIRY_NO_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _root(path: str) -> Path:
    return Path(path).resolve()


def _inquiry_dir(order: Order) -> Path:
    if not order.inquiry_no or not INQUIRY_NO_RE.fullmatch(order.inquiry_no):
        raise ValueError("询案号仅支持字母、数字、短横线和下划线")
    root = _root(get_settings().inquiry_staging_root)
    target = (root / order.inquiry_no).resolve()
    if root not in target.parents:
        raise ValueError("询案目录不合法")
    return target


def _version_relative_path(file_id: int, version_no: int, filename: str) -> str:
    safe_name = Path(filename).name
    return f"{file_id}/v{version_no}-{uuid4().hex}-{safe_name}"


def resolve_version_path(order: Order, version: InquiryFileVersion) -> Path:
    base = _inquiry_dir(order)
    target = (base / version.relative_path).resolve()
    if base not in target.parents:
        raise ValueError("附件路径不合法")
    return target


async def _new_version(
    db: AsyncSession,
    order: Order,
    attachment: InquiryFile,
    content: bytes,
    filename: str,
    content_type: str | None,
    user: User,
    save_source: str,
) -> InquiryFileVersion:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValueError("不支持的附件格式")
    settings = get_settings()
    if len(content) == 0:
        raise ValueError("附件不能为空")
    if len(content) > settings.inquiry_max_file_bytes:
        raise ValueError("单个附件不能超过20MB")
    result = await db.execute(
        select(func.max(InquiryFileVersion.version_no)).where(InquiryFileVersion.file_id == attachment.id)
    )
    version_no = (result.scalar_one_or_none() or 0) + 1
    relative_path = _version_relative_path(attachment.id, version_no, filename)
    version = InquiryFileVersion(
        file_id=attachment.id,
        version_no=version_no,
        relative_path=relative_path,
        content_type=content_type,
        size_bytes=len(content),
        stage_code=order.current_stage_code or "legacy",
        saved_by=user.id,
        save_source=save_source,
    )
    db.add(version)
    await db.flush()
    target = resolve_version_path(order, version)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    attachment.current_version_id = version.id
    db.add(InquiryFileEvent(
        order_id=order.id,
        file_id=attachment.id,
        event_type="version_saved",
        operator_id=user.id,
        stage_code=order.current_stage_code,
        detail=f"v{version_no}:{Path(filename).name}",
    ))
    return version


async def store_uploaded_file(db: AsyncSession, order: Order, upload: UploadFile, user: User) -> InquiryFile:
    filename = Path(upload.filename or "").name
    if not filename:
        raise ValueError("附件名称不能为空")
    live_count = await db.scalar(
        select(func.count(InquiryFile.id)).where(
            InquiryFile.order_id == order.id,
            InquiryFile.deleted_at.is_(None),
        )
    )
    if (live_count or 0) >= get_settings().inquiry_max_files:
        raise ValueError("每个询案最多上传10个附件")
    attachment = InquiryFile(order_id=order.id, original_name=filename, uploaded_by=user.id)
    db.add(attachment)
    await db.flush()
    await _new_version(db, order, attachment, await upload.read(), filename, upload.content_type, user, "upload")
    return attachment


async def save_file_version(
    db: AsyncSession, order: Order, attachment: InquiryFile, content: bytes, user: User, save_source: str = "online_save"
) -> InquiryFileVersion:
    return await _new_version(db, order, attachment, content, attachment.original_name, None, user, save_source)


async def archive_inquiry_folder(db: AsyncSession, order: Order, actor: User) -> OrderArchive:
    if not order.inquiry_no:
        raise ValueError("询案号不能为空")
    source = _inquiry_dir(order)
    if not source.exists():
        raise ValueError("询案暂存文件夹不存在")
    result = await db.execute(
        select(func.max(OrderArchive.archive_version)).where(OrderArchive.order_id == order.id)
    )
    archive_version = (result.scalar_one_or_none() or 0) + 1
    archive_root = _root(get_settings().inquiry_archive_root)
    target = (archive_root / order.inquiry_no / f"归档版本-{archive_version}").resolve()
    if archive_root not in target.parents:
        raise ValueError("归档目录不合法")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    archive = OrderArchive(
        order_id=order.id,
        archive_version=archive_version,
        relative_path=str(target.relative_to(archive_root)),
        archived_by=actor.id,
    )
    db.add(archive)
    db.add(InquiryFileEvent(
        order_id=order.id,
        event_type="archived",
        operator_id=actor.id,
        stage_code=order.current_stage_code,
        detail=f"归档版本-{archive_version}",
    ))
    return archive
