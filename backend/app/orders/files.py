"""Safe filesystem storage for inquiry attachments and archive snapshots."""
from __future__ import annotations

import re
import shutil
import os
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile, mkstemp
from pathlib import PurePosixPath
import zipfile

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.orders.models import InquiryFile, InquiryFileEvent, InquiryFileVersion, Order, OrderArchive
from app.auth.models import User

ALLOWED_SUFFIXES = {".xls", ".xlsx", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".zip"}
INQUIRY_NO_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def is_excel_lock_file(filename: str) -> bool:
    basename = PurePosixPath(str(filename or "").replace("\\", "/")).name
    return basename.startswith("~$") and Path(basename).suffix.lower() in {".xls", ".xlsx"}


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


def _attachment_relative_path(filename: str) -> str:
    raw_name = str(filename or "").replace("\\", "/")
    if not raw_name or raw_name.startswith("/") or re.match(r"^[A-Za-z]:/", raw_name):
        raise ValueError("附件名称不合法")
    parts = raw_name.split("/")
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise ValueError("附件名称不合法")
    return str(PurePosixPath(*parts))


def resolve_attachment_path(order: Order, attachment: InquiryFile) -> Path:
    base = _inquiry_dir(order)
    relative_path = _attachment_relative_path(attachment.current_path or attachment.original_name)
    target = (base / Path(*PurePosixPath(relative_path).parts)).resolve()
    if target == base or base not in target.parents:
        raise ValueError("附件路径不合法")
    return target


def relative_path_for_attachment(attachment: InquiryFile) -> str:
    return _attachment_relative_path(attachment.current_path or attachment.original_name)


def resolve_version_path(order: Order, version: InquiryFileVersion) -> Path:
    base = _inquiry_dir(order)
    target = (base / version.relative_path).resolve()
    if base not in target.parents:
        raise ValueError("附件路径不合法")
    return target


async def resolve_download_path(
    db: AsyncSession,
    order: Order,
    attachment: InquiryFile,
    version: InquiryFileVersion | None = None,
) -> Path | None:
    """Find a stored file in staging, or in its immutable archive after flow archival."""
    active_path = resolve_version_path(order, version) if version else (
        resolve_attachment_path(order, attachment) if attachment.current_path else None
    )
    if active_path is not None and active_path.is_file():
        return active_path

    archive = await db.scalar(
        select(OrderArchive)
        .where(OrderArchive.order_id == order.id)
        .order_by(OrderArchive.archive_version.desc())
        .limit(1)
    )
    if archive is None:
        return active_path
    archive_root = _root(get_settings().inquiry_archive_root)
    archive_relative = _attachment_relative_path(archive.relative_path)
    archive_dir = (archive_root / Path(*PurePosixPath(archive_relative).parts)).resolve()
    if archive_root not in archive_dir.parents:
        raise ValueError("归档目录不合法")
    relative_path = version.relative_path if version else relative_path_for_attachment(attachment)
    safe_relative = _attachment_relative_path(relative_path)
    archived_path = (archive_dir / Path(*PurePosixPath(safe_relative).parts)).resolve()
    if archive_dir not in archived_path.parents:
        raise ValueError("归档附件路径不合法")
    return archived_path if archived_path.is_file() else active_path

async def _new_version(
    db: AsyncSession,
    order: Order,
    attachment: InquiryFile,
    content: bytes,
    filename: str,
    content_type: str | None,
    user: User,
    save_source: str,
) -> InquiryFile:
    relative_path = _attachment_relative_path(filename)
    suffix = Path(relative_path).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValueError("不支持的附件格式")
    settings = get_settings()
    if len(content) == 0:
        raise ValueError("附件不能为空")
    if len(content) > settings.inquiry_max_file_bytes:
        raise ValueError("单个附件不能超过20MB")
    target = (_inquiry_dir(order) / Path(*PurePosixPath(relative_path).parts)).resolve()
    base = _inquiry_dir(order)
    if target == base or base not in target.parents:
        raise ValueError("附件路径不合法")
    target.parent.mkdir(parents=True, exist_ok=True)
    old_path = None
    if attachment.current_path:
        old_path = resolve_attachment_path(order, attachment)
    elif attachment.current_version_id:
        old_version = await db.get(InquiryFileVersion, attachment.current_version_id)
        if old_version:
            old_path = resolve_version_path(order, old_version)
    temp_path = None
    try:
        with NamedTemporaryFile(dir=base, prefix=f".{target.name}.", suffix=".upload", delete=False) as temp:
            temp_path = Path(temp.name)
            temp.write(content)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp_path, target)
        if old_path and old_path != target and old_path.is_file():
            old_path.unlink()
    except Exception:
        if temp_path and temp_path.exists():
            temp_path.unlink()
        raise
    attachment.current_path = relative_path
    attachment.content_type = content_type
    attachment.size_bytes = len(content)
    attachment.content_hash = hashlib.sha256(content).hexdigest()
    attachment.current_version_id = None
    db.add(InquiryFileEvent(
        order_id=order.id,
        file_id=attachment.id,
        event_type="file_saved" if save_source != "upload" else "uploaded",
        operator_id=user.id,
        stage_code=order.current_stage_code,
        detail=PurePosixPath(relative_path).name,
    ))
    return attachment


async def ensure_file_policy(file_policy: str, action: str) -> None:
    allowed = {
        "upload": {"upload", "edit"},
        "edit": {"edit"},
    }
    if action not in allowed:
        raise ValueError("不支持的文件操作")
    if file_policy not in allowed[action]:
        label = "上传" if action == "upload" else "在线编辑"
        raise ValueError(f"当前节点未配置文件{label}权限")


async def store_uploaded_file(
    db: AsyncSession, order: Order, upload: UploadFile, user: User, file_policy: str | None = None
) -> InquiryFile:
    if file_policy is not None:
        await ensure_file_policy(file_policy, "upload")
    relative_path = _attachment_relative_path(upload.filename or "")
    filename = PurePosixPath(relative_path).name
    if is_excel_lock_file(relative_path):
        raise ValueError(f"\u68c0\u6d4b\u5230 Excel \u4e34\u65f6\u6587\u4ef6\uff1a{filename}\uff0c\u8bf7\u5148\u5173\u95ed\u5bf9\u5e94\u5de5\u4f5c\u7c3f\u540e\u518d\u4e0a\u4f20")
    if Path(relative_path).suffix.lower() not in ALLOWED_SUFFIXES:
        raise ValueError("不支持的附件格式")
    existing = (await db.execute(select(InquiryFile).where(
        InquiryFile.order_id == order.id,
        InquiryFile.deleted_at.is_(None),
    ))).scalars().all()
    if any((item.current_path or item.original_name) == relative_path for item in existing):
        raise ValueError("命名存在冲突，请改名后再上传")
    if (_inquiry_dir(order) / Path(*PurePosixPath(relative_path).parts)).exists():
        raise ValueError("命名存在冲突，请改名后再上传")
    live_count = await db.scalar(
        select(func.count(InquiryFile.id)).where(
            InquiryFile.order_id == order.id,
            InquiryFile.deleted_at.is_(None),
        )
    )
    if (live_count or 0) >= get_settings().inquiry_max_files:
        raise ValueError(f"每个询案最多上传{get_settings().inquiry_max_files}个附件")
    attachment = InquiryFile(order_id=order.id, original_name=filename, uploaded_by=user.id)
    db.add(attachment)
    await db.flush()
    await _new_version(db, order, attachment, await upload.read(), relative_path, upload.content_type, user, "upload")
    return attachment


async def save_file_version(
    db: AsyncSession, order: Order, attachment: InquiryFile, content: bytes, user: User, save_source: str = "online_save"
) -> InquiryFile:
    if attachment.content_hash == hashlib.sha256(content).hexdigest():
        return attachment
    return await _new_version(
        db, order, attachment, content, attachment.current_path or attachment.original_name,
        attachment.content_type, user, save_source,
    )


async def delete_uploaded_file(db: AsyncSession, order: Order, attachment: InquiryFile) -> None:
    """Remove active and legacy staged files belonging to an attachment."""
    paths = [resolve_attachment_path(order, attachment)] if attachment.current_path else []
    versions = (await db.execute(
        select(InquiryFileVersion).where(InquiryFileVersion.file_id == attachment.id)
    )).scalars().all()
    paths.extend(resolve_version_path(order, version) for version in versions)
    for path in set(paths):
        if path.is_file():
            path.unlink()


def create_inquiry_zip(order: Order, attachments: list[InquiryFile], versions: dict[int, InquiryFileVersion] | None = None) -> Path | None:
    versions = versions or {}
    entries: list[tuple[Path, str]] = []
    for attachment in attachments:
        try:
            if attachment.current_path:
                relative_path = relative_path_for_attachment(attachment)
                source = resolve_attachment_path(order, attachment)
            elif attachment.id in versions:
                version = versions[attachment.id]
                relative_path = _attachment_relative_path(version.relative_path)
                source = resolve_version_path(order, version)
            else:
                relative_path = relative_path_for_attachment(attachment)
                source = resolve_attachment_path(order, attachment)
        except ValueError:
            continue
        if source.is_file():
            entries.append((source, relative_path))
    if not entries:
        return None

    descriptor, temporary_path = mkstemp(prefix=f"inquiry-{order.id}-", suffix=".zip")
    os.close(descriptor)
    zip_path = Path(temporary_path)
    try:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for source, relative_path in entries:
                archive.write(source, arcname=relative_path)
    except Exception:
        remove_temp_file(zip_path)
        raise
    return zip_path


def remove_temp_file(path: Path) -> None:
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass

async def archive_inquiry_folder(db: AsyncSession, order: Order, actor: User) -> OrderArchive:
    if not order.inquiry_no:
        raise ValueError("询案号不能为空")
    source = _inquiry_dir(order)
    if not source.exists():
        raise ValueError("询案暂存文件夹不存在")
    result = await db.execute(select(func.max(OrderArchive.archive_version)).where(OrderArchive.order_id == order.id))
    archive_version = (result.scalar_one_or_none() or 0) + 1
    archive_root = _root(get_settings().inquiry_archive_root)
    target = (archive_root / order.inquiry_no).resolve()
    if archive_root not in target.parents:
        raise ValueError("归档目录不合法")
    if target.exists():
        raise ValueError("归档目标已存在，请先处理共享目录中的同名询案")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(target))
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
        detail=f"归档目录:{order.inquiry_no}",
    ))
    return archive
