"""Order management API routes with role-based access control."""
from datetime import datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from fastapi.responses import FileResponse
from app.db.session import get_db
from app.auth.models import User
from app.auth.middleware import get_current_user, require_admin, require_approver
from app.orders import schemas, service
from app.orders.models import InquiryFile, InquiryFileVersion, Order, Approval
from app.orders import files as inquiry_files
from app.orders import onlyoffice
from app.workflow import config_service
from app.workflow.config_models import WorkflowConfigVersion

router = APIRouter(prefix="/api/orders", tags=["订单管理"])


async def _get_order_detail_access(
    db: AsyncSession, order_id: int, current_user: User
) -> Order:
    """Return an order only when the user may access its detail page."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    if current_user.role == "approver":
        approver_nodes = await service._get_user_approver_node_ids(db, current_user.id)
        result = await db.execute(
            select(Approval).where(
                and_(Approval.order_id == order_id, Approval.approver_id == current_user.id)
            ).limit(1)
        )
        has_approved = result.scalar_one_or_none() is not None
        can_see = (
            order.current_node_id in approver_nodes
            or order.created_by == current_user.id
            or has_approved
            or await service.can_handle_current_inquiry_stage(db, order, current_user)
        )
        if not can_see:
            raise HTTPException(status_code=404, detail="订单不存在")
    return order


@router.post("", response_model=schemas.OrderResponse)
async def create_order(
    body: schemas.OrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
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
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        order = await service.create_inquiry(db, inquiry_no, customer_name, files, current_user)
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
    filter_type: str | None = Query(default=None,
        description="dashboard card filter: today_new/in_progress/pending_approval/paused/abnormal/today_completed/week_completed/month_completed"),
    my_approvals: bool = Query(default=False),
    my_nodes_only: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List orders with role-based filtering and pagination."""
    approver_node_ids = await service._get_user_approver_node_ids(db, current_user.id)
    items, total = await service.list_orders(
        db, current_user, approver_node_ids, page, page_size, status, node, search, filter_type, my_approvals, my_nodes_only
    )
    return schemas.OrderListResponse(
        items=[schemas.OrderResponse.model_validate(o) for o in items],
        total=total,
        page=page,
        page_size=page_size,
    )



@router.get("/entry-history", response_model=schemas.EntryHistoryResponse)
async def entry_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List order entry history within the role's allowed scope."""
    if current_user.role == "admin":
        raise HTTPException(status_code=403, detail="管理员不能查看录入历史")
    if current_user.role != "viewer" and not current_user.can_create_orders:
        raise HTTPException(status_code=403, detail="没有录入历史查看权限")
    items, total = await service.get_entry_history(
        db,
        current_user,
        page=page,
        page_size=page_size,
        search=search,
        status_filter=status,
        start_date=start_date,
        end_date=end_date,
    )
    return schemas.EntryHistoryResponse(
        items=[schemas.EntryHistoryItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/tasks/my", response_model=schemas.WorkflowTaskListResponse)
async def my_workflow_tasks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the current user's approval and material tasks."""
    return schemas.WorkflowTaskListResponse(items=await service.get_my_tasks(db, current_user))

@router.get("/{order_id}", response_model=schemas.OrderResponse)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get order detail. Approvers only see orders in their scope."""
    order = await _get_order_detail_access(db, order_id, current_user)

    resp = schemas.OrderResponse.model_validate(order)
    resp.can_user_approve = await service.can_approve(db, current_user, order)
    resp.can_edit_files = await service.can_edit_inquiry_files(db, order, current_user)
    resp.can_complete_stage = await service.can_handle_current_inquiry_stage(db, order, current_user)
    resp.can_reject_stage = await service.can_reject_current_inquiry_stage(db, order, current_user)
    try:
        rule = await config_service.get_order_stage_rule(db, order)
    except LookupError:
        rule = None
    if rule is not None:
        version = await db.get(WorkflowConfigVersion, rule.workflow_version_id)
        resp.workflow_version_no = version.version_no if version else None
        resp.completion_target_stage_codes = sorted(rule.complete_targets)
        resp.reject_target_stage_codes = sorted(rule.reject_targets)
        resp.can_upload_files = rule.file_policy in ("upload", "edit")
    return resp


@router.post("/{order_id}/approve", response_model=schemas.OrderResponse)
async def approve_order(
    order_id: int,
    body: schemas.ApprovalRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_approver),
):
    """Approve or reject an order, dispatching to the multi-level system when applicable."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # Check permission
    if not await service.can_approve(db, current_user, order):
        raise HTTPException(status_code=403, detail="您无权审批该订单")

    # Execute approval (multi-level aware; falls back to legacy for old orders)
    try:
        updated = await service.approve_order_at_level(
            db, order, current_user,
            action=body.action,
            target_node_id=body.target_node_id,
            reject_target=body.reject_target,
            comment=body.comment,
        )
        await db.refresh(updated)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return updated


@router.get("/{order_id}/level", response_model=schemas.OrderLevelInfo | None)
async def get_order_level(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the order's current level info (None for legacy orders without
    an entry in order_current_levels)."""
    await _get_order_detail_access(db, order_id, current_user)
    return await service.get_order_level_info(db, order_id)


@router.get("/{order_id}/approval-flow", response_model=schemas.ApprovalFlowResponse)
async def get_approval_flow(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _get_order_detail_access(db, order_id, current_user)
    flow = await service.get_order_approval_flow(db, order_id)
    if flow is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    approver_nodes = set()
    if current_user.role == "approver":
        approver_nodes = set(await service._get_user_approver_node_ids(db, current_user.id))
    for node in flow["nodes"]:
        can_view = current_user.role in ("admin", "viewer") or node["node_id"] in approver_nodes
        node["can_view_detail"] = can_view
        node["detail_denied_reason"] = None if can_view else "无权查看该节点审批明细"
    return flow


@router.get(
    "/{order_id}/approval-flow/nodes/{node_id}/detail",
    response_model=schemas.ApprovalFlowNodeDetailResponse,
)
async def get_approval_node_detail(
    order_id: int,
    node_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return one approval node's detail after enforcing node-level access."""
    await _get_order_detail_access(db, order_id, current_user)
    if current_user.role == "approver":
        approver_nodes = await service._get_user_approver_node_ids(db, current_user.id)
        if node_id not in approver_nodes:
            raise HTTPException(status_code=403, detail="无权查看该节点审批明细")
    detail = await service.get_order_approval_node_detail(db, order_id, node_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="审批节点不存在")
    return detail


@router.get(
    "/{order_id}/history",
    response_model=list[schemas.OrderHistoryResponse],
)
async def get_history(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the full transition history for an order."""
    await _get_order_detail_access(db, order_id, current_user)
    items = await service.get_order_history(db, order_id)
    return [schemas.OrderHistoryResponse.model_validate(h) for h in items]


@router.get("/approvals/my", response_model=schemas.ApprovalHistoryResponse)
async def my_approval_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return current user's legacy and multi-level approval records."""
    records, total = await service.get_my_approval_history(
        db, current_user, page=page, page_size=page_size
    )
    return schemas.ApprovalHistoryResponse(
        items=[schemas.ApprovalRecord.model_validate(record) for record in records],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/transitions/my", response_model=schemas.TransitionHistoryResponse)
async def my_transition_records(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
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
    current_user: User = Depends(get_current_user),
):
    await _get_order_detail_access(db, order_id, current_user)
    files = (await db.execute(
        select(InquiryFile).where(InquiryFile.order_id == order_id, InquiryFile.deleted_at.is_(None)).order_by(InquiryFile.id)
    )).scalars().all()
    items = []
    for attachment in files:
        version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
        if attachment.current_path:
            path = inquiry_files.resolve_attachment_path(await service.get_order(db, order_id), attachment)
            size_bytes = attachment.size_bytes
        else:
            path = inquiry_files.resolve_version_path(await service.get_order(db, order_id), version) if version else None
            size_bytes = version.size_bytes if version else 0
        items.append({
            "id": attachment.id,
            "original_name": attachment.original_name,
            "uploaded_by": attachment.uploaded_by,
            "current_version": 0,
            "size_bytes": size_bytes if path is None or path.is_file() else 0,
            "can_delete": service.can_delete_inquiry_file(attachment, current_user),
            "can_edit": await service.can_edit_inquiry_files(db, await service.get_order(db, order_id), current_user),
            "is_excel": attachment.original_name.lower().endswith((".xls", ".xlsx")),
        })
    return items


@router.post("/{order_id}/files")
async def upload_inquiry_files(
    order_id: int,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    if not await service.can_upload_inquiry_files(db, order, current_user):
        raise HTTPException(status_code=403, detail="您不是当前节点的处理人")
    try:
        attachments = [await inquiry_files.store_uploaded_file(db, order, upload, current_user, file_policy="upload") for upload in files]
        return {"ids": [attachment.id for attachment in attachments]}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{order_id}/files/{file_id}/download")
async def download_inquiry_file(
    order_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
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
    attachment = await _get_attachment(db, order_id, file_id)
    version = await db.get(InquiryFileVersion, attachment.current_version_id) if attachment.current_version_id else None
    path = inquiry_files.resolve_attachment_path(order, attachment) if attachment.current_path else (
        inquiry_files.resolve_version_path(order, version) if version else None
    )
    if order is None or path is None:
        raise HTTPException(status_code=404, detail="在线文档不存在")
    return FileResponse(path, filename=attachment.original_name)


@router.get("/{order_id}/files/{file_id}/editor-config")
async def inquiry_editor_config(
    order_id: int, file_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
):
    order = await _get_order_detail_access(db, order_id, current_user)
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
    current_user: User = Depends(get_current_user),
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
    return await onlyoffice.save_callback(db, order, attachment, actor, payload)


@router.delete("/{order_id}/files/{file_id}")
async def delete_inquiry_file(
    order_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    attachment = await _get_attachment(db, order_id, file_id)
    if not service.can_delete_inquiry_file(attachment, current_user):
        raise HTTPException(status_code=403, detail="仅原上传人可删除附件")
    await inquiry_files.delete_uploaded_file(db, order, attachment)
    attachment.deleted_at = datetime.utcnow()
    return {"message": "附件已删除"}


@router.post("/{order_id}/complete-stage", response_model=schemas.OrderResponse)
async def complete_inquiry_stage(
    order_id: int,
    body: schemas.StageAdvanceRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    try:
        updated = await service.complete_inquiry_stage(
            db,
            order,
            current_user,
            target_stage_code=body.target_stage_code if body else None,
            transition_key=body.transition_key if body else None,
        )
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
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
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
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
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
    current_user: User = Depends(get_current_user),
):
    order = await _get_order_detail_access(db, order_id, current_user)
    try:
        updated = await service.update_project_no(db, order, current_user, str(body.get("project_no", "")))
        await db.refresh(updated)
        return updated
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{order_id}/targets", response_model=list[int])
async def get_allowed_targets(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_approver),
):
    """Get valid jump targets for an order at its current node."""
    order = await service.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    return await service._get_allowed_transitions(db, order.current_node_id)
