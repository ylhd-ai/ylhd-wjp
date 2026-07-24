"""Admin management API routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func
from app.db.session import get_db
from app.auth.middleware import require_admin, require_admin_or_viewer
from app.auth.models import User, NodeApprover, NodeTransition
from app.admin import schemas

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


# ── User Management ────────────────────────────────────────

@router.get("/users", response_model=list[schemas.AdminUserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_viewer),
):
    """List all users with their approver node assignments."""
    result = await db.execute(select(User).order_by(User.id))
    users = list(result.scalars().all())

    out = []
    for u in users:
        r = await db.execute(
            select(NodeApprover.node_id).where(NodeApprover.user_id == u.id)
        )
        node_ids = [row[0] for row in r.all()]
        out.append(schemas.AdminUserOut(
            id=u.id,
            wecom_userid=u.wecom_userid,
            display_name=u.display_name,
            role=u.role,
            is_active=u.is_active,
            wecom_status=u.wecom_status,
            approver_node_ids=node_ids,
        ))
    return out


@router.put("/users/{user_id}", response_model=schemas.AdminUserOut)
async def update_user(
    user_id: int,
    body: schemas.AdminUserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_viewer),
):
    """Update user role, active status, and approver node assignments."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active

    # Replace approver node assignments
    if body.approver_node_ids is not None:
        await db.execute(
            delete(NodeApprover).where(NodeApprover.user_id == user_id)
        )
        for nid in body.approver_node_ids:
            db.add(NodeApprover(node_id=nid, user_id=user_id, approval_mode="any"))

    await db.flush()

    # Re-read approver node IDs
    r = await db.execute(
        select(NodeApprover.node_id).where(NodeApprover.user_id == user.id)
    )
    node_ids = [row[0] for row in r.all()]

    return schemas.AdminUserOut(
        id=user.id,
        wecom_userid=user.wecom_userid,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        wecom_status=user.wecom_status,
        approver_node_ids=node_ids,
    )


@router.post("/users/sync", response_model=dict)
async def sync_users(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Sync users from WeChat Work (placeholder)."""
    return {"synced": 0, "message": "企微同步功能待接入通讯录API"}


# ── Config: Transitions ────────────────────────────────────

@router.get("/config/transitions", response_model=list[schemas.NodeTransitionOut])
async def list_transitions(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """List all node transition rules."""
    result = await db.execute(select(NodeTransition).order_by(NodeTransition.id))
    return list(result.scalars().all())


@router.post("/config/transitions", response_model=schemas.NodeTransitionOut)
async def add_transition(
    body: schemas.NodeTransitionIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Add a node transition rule."""
    existing = await db.execute(
        select(NodeTransition).where(
            (NodeTransition.from_node == body.from_node) &
            (NodeTransition.to_node == body.to_node)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="该跳转规则已存在")

    t = NodeTransition(from_node=body.from_node, to_node=body.to_node)
    db.add(t)
    await db.flush()
    return t


@router.delete("/config/transitions/{transition_id}", response_model=dict)
async def delete_transition(
    transition_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Delete a node transition rule."""
    result = await db.execute(
        select(NodeTransition).where(NodeTransition.id == transition_id)
    )
    t = result.scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="规则不存在")
    await db.delete(t)
    return {"ok": True}


# ── Config: Node Approvers ─────────────────────────────────

@router.get("/config/node-approvers", response_model=list[schemas.NodeApproverOut])
async def list_node_approvers(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """List all node-approver bindings with user names."""
    result = await db.execute(
        select(
            NodeApprover.id,
            NodeApprover.node_id,
            NodeApprover.user_id,
            User.display_name.label("user_name"),
            NodeApprover.approval_mode,
        )
        .join(User, NodeApprover.user_id == User.id)
        .order_by(NodeApprover.node_id, NodeApprover.id)
    )
    rows = result.all()
    return [schemas.NodeApproverOut(
        id=row[0], node_id=row[1], user_id=row[2],
        user_name=row[3], approval_mode=row[4],
    ) for row in rows]


@router.post("/config/node-approvers", response_model=schemas.NodeApproverOut)
async def add_node_approver(
    body: schemas.NodeApproverIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Bind an approver to a node."""
    existing = await db.execute(
        select(NodeApprover).where(
            (NodeApprover.node_id == body.node_id) &
            (NodeApprover.user_id == body.user_id)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="该审批人已绑定到此节点")

    na = NodeApprover(
        node_id=body.node_id,
        user_id=body.user_id,
        approval_mode=body.approval_mode,
    )
    db.add(na)
    await db.flush()

    r = await db.execute(
        select(User.display_name).where(User.id == body.user_id)
    )
    user_name = r.scalar_one()

    return schemas.NodeApproverOut(
        id=na.id, node_id=na.node_id, user_id=na.user_id,
        user_name=user_name, approval_mode=na.approval_mode,
    )


@router.put("/config/node-approvers/{binding_id}", response_model=schemas.NodeApproverOut)
async def update_node_approver(
    binding_id: int,
    body: schemas.NodeApproverUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Update an approver's approval mode for a node."""
    r = await db.execute(
        select(NodeApprover, User.display_name)
        .join(User, NodeApprover.user_id == User.id)
        .where(NodeApprover.id == binding_id)
    )
    row = r.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="绑定不存在")
    na, user_name = row
    na.approval_mode = body.approval_mode
    await db.flush()
    return schemas.NodeApproverOut(
        id=na.id, node_id=na.node_id, user_id=na.user_id,
        user_name=user_name, approval_mode=na.approval_mode,
    )


@router.delete("/config/node-approvers/{binding_id}", response_model=dict)
async def delete_node_approver(
    binding_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Remove an approver from a node."""
    r = await db.execute(
        select(NodeApprover).where(NodeApprover.id == binding_id)
    )
    na = r.scalar_one_or_none()
    if not na:
        raise HTTPException(status_code=404, detail="绑定不存在")
    await db.delete(na)
    return {"ok": True}
