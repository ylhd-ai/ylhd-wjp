"""Order management API routes with role-based access control."""
from datetime import datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from app.db.session import get_db
from app.auth.models import User
from app.auth.middleware import require_business_user, require_admin
from app.orders import schemas, service
from app.orders.models import InquiryFile, InquiryFileVersion, Order
from app.orders import files as inquiry_files
from app.orders import onlyoffice
from app.workflow import config_service
from app.erp import service as erp_service
from app.developer.service import get_or_create_erp_runtime_config

router = APIRouter(prefix="/api/orders", tags=["订单管理"])


async def sync_entered_erp_stage(db: AsyncSession, order: Order, *, gateway: object) -> dict:
    """Fetch ERP data immediately after a normal flow enters an ERP stage."""
    if not erp_service.is_erp_auto_sync_stage(order.current_stage_code):
        return {"status": "skipped"}
    runtime = await get_or_create_erp_runtime_config(db)
    return await erp_service.refresh_current_erp_stage(
        db,
        order.id,
        gateway=gateway,
        trigger="entry",
        material_interval_minutes=runtime.material_sync_interval_minutes,
    )


async def _get_order_detail_access(
    db: AsyncSession, order_id: int, current_user: User
) -> Order:
    """Return an order for any business user with read access."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if not await service._can_view_order(db, order, current_user):
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


async def _get_order_operation_access(
    db: AsyncSession, order_id: int, current_user: User
) -> Order:
    """Return an order only for its current operator or a business admin."""
    order = await _get_order_detail_access(db, order_id, current_user)
    if not await service.can_operate_order(db, order, current_user):
        raise HTTPException(status_code=403, detail="仅当前节点处理人或管理员可以操作订单")
    return order

@router.post("", response_model=schemas.OrderResponse)
async def create_order(
    body: schemas.OrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Create a new order, entering node 1 (initial review)."""
    try:
        return await service.create_order(db, body.model_dump(), current_user)
    except ValueError as exc:
        status_code = 403 if "录入权限" in str(exc) else 409
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.post("/inquiries", response_model=schemas.OrderResponse)
async def create_inquiry(
    customer_name: str = Form(...),
    inquiry_no: str = Form(...),
    customer_level: str | None = Form(default=None),
    quantity: float | None = Form(default=None),
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    try:
        order = await service.create_inquiry(
            db,
            inquiry_no,
            customer_name,
            files,
            current_user,
            customer_level=customer_level,
            quantity=quantity,
        )
        await db.refresh(order)
        return order
    except ValueError as exc:
        status_code = 403 if "权限" in str(exc) else 409
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get("", response_model=schemas.OrderListResponse)
async def list_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(default=None),
    node: int | None = Query(default=None, ge=1, le=6),
    search: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    handler: int | None = Query(default=None, ge=1),
    filter_type: str | None = Query(default=None,
        description="dashboard card filter: today_new/in_progress/pending_tasks/paused/abnormal/today_completed/week_completed/month_completed/month_new/delivery_risk/stage_overdue"),
    my_nodes_only: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """List orders with role-based filtering and pagination."""
    items, total = await service.list_orders(
        db, current_user, page, page_size, status, node, search, filter_type, my_nodes_only,
        stage_filter=stage, handler_filter=handler,
    )
    return schemas.OrderListResponse(
        items=[schemas.OrderResponse.model_validate(o) for o in items],
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/filter-options", response_model=schemas.OrderFilterOptionsResponse)
async def order_filter_options(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return workflow-backed options for the order list filters."""
    del current_user
    handlers = await service.list_order_filter_options(db)
    return schemas.OrderFilterOptionsResponse(
        handlers=[schemas.OrderFilterHandler.model_validate(item) for item in handlers]
    )

@router.get("/tasks/my", response_model=schemas.WorkflowTaskListResponse)
async def my_workflow_tasks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return the current user's workflow handling tasks."""
    return schemas.WorkflowTaskListResponse(items=await service.get_my_tasks(db, current_user))

@router.get("/{order_id}", response_model=schemas.OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Get order detail within the current user's workflow scope."""
    order = await _get_order_detail_access(db, order_id, current_user)

    resp = schemas.OrderResponse.model_validate(order)
    resp.creator_name = await db.scalar(
        select(User.display_name).where(User.id == order.created_by)
    )
    resp.current_handler_name = await service.get_current_handler_name(db, order)
    resp.can_operate_order = await service.can_operate_order(db, order, current_user)
    resp.can_download_files = resp.can_operate_order
    resp.can_edit_files = await service.can_edit_inquiry_files(db, order, current_user)
    resp.can_edit_basic_info = resp.can_operate_order
    resp.can_complete_stage = await service.can_handle_current_inquiry_stage(db, order, current_user)
    resp.can_reject_stage = await service.can_reject_current_inquiry_stage(db, order, current_user)
    try:
        rule = await config_service.get_order_stage_rule(db, order)
    except LookupError:
        rule = None
    if rule is not None:
        resp.completion_target_stage_codes = sorted(rule.complete_targets)
        resp.reject_target_stage_codes = sorted(rule.reject_targets)
        resp.special_target_stage_codes = {key: sorted(value) for key, value in rule.special_targets.items()}
        resp.can_upload_files = resp.can_operate_order and rule.file_policy in ("upload", "edit")
    return resp



@router.get(
    "/{order_id}/history-view",
    response_model=schemas.OrderHistoryViewResponse,
)
async def get_history_view(
    order_id: int,
    stage_code: str = Query(..., min_length=1, max_length=64),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return a read-only historical stage projection."""
    await _get_order_detail_access(db, order_id, current_user)
    try:
        result = await service.get_order_history_view(db, order_id, stage_code, current_user)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if result["content_type"] == "erp":
        from app.erp.routes import get_erp_detail

        result["erp"] = (await get_erp_detail(order_id, db=db, current_user=current_user)).model_dump()
    elif result["content_type"] == "mes":
        from app.mes.routes import get_mes_detail

        mes_detail = await get_mes_detail(order_id, db=db, current_user=current_user)
        result["mes"] = [item.model_dump() for item in mes_detail.items]
    return schemas.OrderHistoryViewResponse.model_validate(result)

@router.get("/{order_id}/history-view/files/{file_id}/download")
async def download_history_file(
    order_id: int,
    file_id: int,
    version_id: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Download a history-view file, preserving the version shown for its stage."""
    order = await _get_order_detail_access(db, order_id, current_user)
    attachment = await _get_attachment(db, order_id, file_id)
    version = await db.get(InquiryFileVersion, version_id) if version_id else None
    if version is not None and version.file_id != attachment.id:
        raise HTTPException(status_code=404, detail="附件版本不存在")
    if version is None and attachment.current_version_id:
        version = await db.get(InquiryFileVersion, attachment.current_version_id)
    path = inquiry_files.resolve_version_path(order, version) if version else (
        inquiry_files.resolve_attachment_path(order, attachment) if attachment.current_path else None
    )
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="附件文件不存在")
    return FileResponse(
        path,
        filename=attachment.original_name,
        media_type=(version.content_type if version else None) or attachment.content_type or "application/octet-stream",
    )

@router.get("/{order_id}/history-view/files/{file_id}/viewer-config")
async def history_file_viewer_config(
    order_id: int,
    file_id: int,
    version_id: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return a read-only OnlyOffice configuration for a historical Excel file."""
    order = await _get_order_detail_access(db, order_id, current_user)
    attachment = await _get_attachment(db, order_id, file_id)
    version = await db.get(InquiryFileVersion, version_id) if version_id else None
    if version is not None and version.file_id != attachment.id:
        raise HTTPException(status_code=404, detail="附件版本不存在")
    if version is None and attachment.current_version_id:
        version = await db.get(InquiryFileVersion, attachment.current_version_id)
    if not attachment.original_name.lower().endswith((".xls", ".xlsx")):
        raise HTTPException(status_code=409, detail="仅支持在线查看xls或xlsx文件")
    return onlyoffice.build_history_viewer_config(order, attachment, version, current_user)


@router.get("/{order_id}/history-view/files/{file_id}/office-download")
async def history_office_download(
    order_id: int,
    file_id: int,
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Serve the immutable historical file used by the read-only viewer."""
    claims = onlyoffice.verify_token(token)
    if (
        claims.get("kind") != "office_history_file"
        or claims.get("order_id") != order_id
        or claims.get("file_id") != file_id
    ):
        raise HTTPException(status_code=403, detail="在线历史文档访问被拒绝")
    order = await service.get_order(db, order_id)
    actor = await db.get(User, claims.get("user_id"))
    if order is None or actor is None:
        raise HTTPException(status_code=404, detail="在线历史文档上下文不存在")
    if not await service._can_view_order(db, order, actor):
        raise HTTPException(status_code=403, detail="您无权查看此订单资料")
    attachment = await _get_attachment(db, order_id, file_id)
    version_id = claims.get("version_id")
    version = await db.get(InquiryFileVersion, version_id) if version_id else None
    if version is not None and version.file_id != attachment.id:
        raise HTTPException(status_code=404, detail="附件版本不存在")
    if version is None and attachment.current_version_id:
        version = await db.get(InquiryFileVersion, attachment.current_version_id)
    path = inquiry_files.resolve_version_path(order, version) if version else (
        inquiry_files.resolve_attachment_path(order, attachment) if attachment.current_path else None
    )
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="附件文件不存在")
    return FileResponse(
        path,
        filename=attachment.original_name,
        media_type=(version.content_type if version else None) or attachment.content_type or "application/octet-stream",
    )

@router.put("/{order_id}/basic-info", response_model=schemas.OrderResponse)
async def update_order_basic_info(
    order_id: int,
    body: schemas.OrderBasicInfoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Update editable order summary fields without changing workflow state."""
    order = await _get_order_operation_access(db, order_id, current_user)
    try:
        updated = await service.update_order_basic_info(
            db,
            order,
            current_user,
            body.customer_name,
            body.customer_level,
            body.quantity,
        )
        await db.refresh(updated)
        resp = schemas.OrderResponse.model_validate(updated)
        resp.can_operate_order = await service.can_operate_order(db, updated, current_user)
        resp.can_download_files = resp.can_operate_order
        resp.can_edit_basic_info = resp.can_operate_order
        return resp
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get(
    "/{order_id}/history",
    response_model=list[schemas.OrderHistoryResponse],
)
async def get_history(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Get the full transition history for an order."""
    await _get_order_detail_access(db, order_id, current_user)
    items = await service.get_order_history(db, order_id)
    return [schemas.OrderHistoryResponse.model_validate(h) for h in items]


@router.get("/transitions/my", response_model=schemas.TransitionHistoryResponse)
async def my_transition_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return the current user's own material-stage transition records."""
    records, total = await service.get_my_transition_history(
        db, current_user, page=page, page_size=page_size
    )
    return schemas.TransitionHistoryResponse(
        items=[schemas.TransitionRecord.model_validate(record) for record in records],
        total=total,
        page=page,
        page_size=page_size,
    )


async def _get_attachment(db: AsyncSession, order_id: int, file_id: int) -> InquiryFile:
    attachment = await db.scalar(
        select(InquiryFile).where(InquiryFile.id == file_id, InquiryFile.order_id == order_id)
    )
    if attachment is None or attachment.deleted_at is not None:
        raise HTTPException(status_code=404, detail="附件不存在")
    return attachment


@router.get("/{order_id}/files")
async def list_inquiry_files(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    can_operate = await service.can_operate_order(db, order, current_user)
    files = (await db.execute(
        select(InquiryFile).where(InquiryFile.order_id == order_id, InquiryFile.deleted_at.is_(None)).order_by(InquiryFile.id)
    )).scalars().all()
    items = []
    for attachment in files:
        version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
        if attachment.current_path:
            path = inquiry_files.resolve_attachment_path(order, attachment)
            size_bytes = attachment.size_bytes
        else:
            path = inquiry_files.resolve_version_path(order, version) if version else None
            size_bytes = version.size_bytes if version else 0
        items.append({
            "id": attachment.id,
            "original_name": attachment.original_name,
            "relative_path": attachment.current_path or (version.relative_path if version else attachment.original_name),
            "uploaded_by": attachment.uploaded_by,
            "current_version": 0,
            "size_bytes": size_bytes if path is None or path.is_file() else 0,
            "can_download": can_operate,
            "can_delete": can_operate and service.can_delete_inquiry_file(attachment, current_user),
            "can_edit": can_operate and await service.can_edit_inquiry_files(db, order, current_user),
            "is_excel": attachment.original_name.lower().endswith((".xls", ".xlsx")),
        })
    return items


@router.post("/{order_id}/files")
async def upload_inquiry_files(
    order_id: int,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    if not await service.can_upload_inquiry_files(db, order, current_user):
        raise HTTPException(status_code=403, detail="您不是当前节点的处理人")
    attachments = []
    try:
        for upload in files:
            attachments.append(await inquiry_files.store_uploaded_file(db, order, upload, current_user, file_policy="upload"))
        return {"ids": [attachment.id for attachment in attachments]}
    except ValueError as exc:
        for attachment in attachments:
            await inquiry_files.delete_uploaded_file(db, order, attachment)
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{order_id}/files/download-all")
async def download_all_inquiry_files(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    attachments = (await db.execute(
        select(InquiryFile).where(
            InquiryFile.order_id == order_id,
            InquiryFile.deleted_at.is_(None),
        ).order_by(InquiryFile.id)
    )).scalars().all()
    versions = {}
    for attachment in attachments:
        if not attachment.current_path and attachment.current_version_id:
            version = await db.get(InquiryFileVersion, attachment.current_version_id)
            if version is not None:
                versions[attachment.id] = version
    try:
        zip_path = inquiry_files.create_inquiry_zip(order, attachments, versions)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="资料打包失败") from exc
    if zip_path is None:
        raise HTTPException(status_code=404, detail="暂无可下载资料")
    filename = f"询案_{order.inquiry_no or order.id}_资料.zip"
    return FileResponse(
        zip_path,
        filename=filename,
        media_type="application/zip",
        background=BackgroundTask(inquiry_files.remove_temp_file, zip_path),
    )

@router.get("/{order_id}/files/{file_id}/download")
async def download_inquiry_file(
    order_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    attachment = await _get_attachment(db, order_id, file_id)
    version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
    path = inquiry_files.resolve_attachment_path(order, attachment) if attachment.current_path else (
        inquiry_files.resolve_version_path(order, version) if version else None
    )
    if path is None:
        raise HTTPException(status_code=404, detail="附件文件不存在")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="附件文件不存在")
    return FileResponse(path, filename=attachment.original_name, media_type=version.content_type or "application/octet-stream")


@router.get("/{order_id}/files/{file_id}/office-download")
async def office_download(order_id: int, file_id: int, token: str, db: AsyncSession = Depends(get_db)):
    claims = onlyoffice.verify_token(token)
    if claims.get("kind") != "office_file" or claims.get("order_id") != order_id or claims.get("file_id") != file_id:
        raise HTTPException(status_code=403, detail="在线文档访问被拒绝")
    order = await service.get_order(db, order_id)
    actor = await db.get(User, claims.get("user_id"))
    if order is None or actor is None:
        raise HTTPException(status_code=404, detail="在线文档上下文不存在")
    if not await service.can_operate_order(db, order, actor):
        raise HTTPException(status_code=403, detail="仅当前节点处理人或管理员可以下载资料")
    attachment = await _get_attachment(db, order_id, file_id)
    version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
    path = inquiry_files.resolve_attachment_path(order, attachment) if attachment.current_path else (
        inquiry_files.resolve_version_path(order, version) if version else None
    )
    if path is None:
        raise HTTPException(status_code=404, detail="在线文档不存在")
    return FileResponse(path, filename=attachment.original_name)


@router.get("/{order_id}/files/{file_id}/editor-config")
async def inquiry_editor_config(
    order_id: int, file_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_business_user)
):
    order = await _get_order_operation_access(db, order_id, current_user)
    if not await service.can_edit_inquiry_files(db, order, current_user):
        raise HTTPException(status_code=403, detail="您不是当前节点的处理人")
    attachment = await _get_attachment(db, order_id, file_id)
    if not attachment.original_name.lower().endswith((".xls", ".xlsx")):
        raise HTTPException(status_code=409, detail="仅支持在线编辑xls或xlsx文件")
    version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
    editor_config = onlyoffice.build_editor_config(order, attachment, version, current_user)
    await onlyoffice.open_editor_session(db, order, attachment, editor_config["config"]["document"]["key"])
    return editor_config


@router.get("/{order_id}/editor-sessions")
async def inquiry_editor_sessions(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    await _get_order_detail_access(db, order_id, current_user)
    sessions = await onlyoffice.get_editor_sessions(db, order_id)
    return [{
        "file_id": session.file_id,
        "is_open": bool(session.is_open),
        "has_unsaved_changes": bool(session.has_unsaved_changes),
        "last_error": session.last_error,
        "saved_at": session.saved_at,
    } for session in sessions]


@router.post("/files/{file_id}/onlyoffice/callback")
async def onlyoffice_callback(file_id: int, payload: dict, token: str, db: AsyncSession = Depends(get_db)):
    claims = onlyoffice.verify_token(token)
    if claims.get("kind") != "office_callback" or claims.get("file_id") != file_id:
        raise HTTPException(status_code=403, detail="在线文档回调被拒绝")
    order = await service.get_order(db, claims["order_id"])
    actor = await db.get(User, claims["user_id"])
    if order is None or actor is None:
        raise HTTPException(status_code=404, detail="在线文档上下文不存在")
    attachment = await _get_attachment(db, order.id, file_id)
    if onlyoffice.should_save_callback(payload) and not await service.can_edit_inquiry_files(db, order, actor):
        raise HTTPException(status_code=403, detail="当前节点已不允许在线编辑该文件")
    return await onlyoffice.save_callback(db, order, attachment, actor, payload)


@router.delete("/{order_id}/files/{file_id}")
async def delete_inquiry_file(
    order_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    attachment = await _get_attachment(db, order_id, file_id)
    if not service.can_delete_inquiry_file(attachment, current_user):
        raise HTTPException(status_code=403, detail="仅原上传人可删除附件")
    await inquiry_files.delete_uploaded_file(db, order, attachment)
    attachment.deleted_at = datetime.utcnow()
    return {"message": "附件已删除"}


@router.post("/{order_id}/complete-stage", response_model=schemas.OrderResponse)
async def complete_inquiry_stage(
    order_id: int,
    request: Request,
    body: schemas.StageAdvanceRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    try:
        updated = await service.complete_inquiry_stage(
            db,
            order,
            current_user,
            target_stage_code=body.target_stage_code if body else None,
            transition_key=body.transition_key if body else None,
        )
        if erp_service.is_erp_auto_sync_stage(updated.current_stage_code):
            gateway = getattr(request.app.state, "erp_gateway", None)
            if gateway is None:
                raise HTTPException(status_code=503, detail="ERP 连接尚未初始化")
            await sync_entered_erp_stage(db, updated, gateway=gateway)
        await db.refresh(updated)
        return updated
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{order_id}/reject-stage", response_model=schemas.OrderResponse)
async def reject_inquiry_stage(
    order_id: int,
    body: schemas.StageRejectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    try:
        updated = await service.reject_inquiry_stage(
            db, order, current_user, body.comment, target_stage_code=body.target_stage_code
        )
        await db.refresh(updated)
        return updated
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{order_id}/lifecycle", response_model=schemas.OrderResponse)
async def change_order_lifecycle(
    order_id: int,
    body: schemas.OrderLifecycleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    try:
        updated = await service.change_order_lifecycle(
            db, order, current_user, body.action, body.comment or ""
        )
        await db.refresh(updated)
        return updated
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{order_id}/project-no", response_model=schemas.OrderResponse)
async def update_project_no(
    order_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    order = await _get_order_operation_access(db, order_id, current_user)
    try:
        updated = await service.update_project_no(db, order, current_user, str(body.get("project_no", "")))
        await db.refresh(updated)
        return updated
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
