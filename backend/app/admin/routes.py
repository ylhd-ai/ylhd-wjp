"""Admin management API routes."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, update
from app.db.session import get_db
from app.config import get_settings
from app.auth.middleware import require_admin
from app.auth.models import User, NodeTransition
from app.auth.routes import hash_password
from app.workflow.level_models import (
    NodeApprovalLevel, LevelApprover, OrderCurrentLevel, LevelApprovalRecord, OrderStageAssignee,
)
from app.workflow.inquiry_stages import STAGES
from app.workflow.graph import NODES
from app.admin import schemas
from app.admin.models import AdminAuditLog
from app.orders import service as order_service
from app.orders.models import NotificationOutbox, Order
from app.workflow import config_service
from app.workflow.config_models import (
    StageReminderLog, StageSlaRule, WorkflowConfigVersion, WorkflowStageRule, WorkflowStageRuleAssignee,
)

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


async def _write_audit(db: AsyncSession, admin: User, action: str, target: str, detail: dict) -> None:
    """Persist an admin configuration audit record (who/when/what changed)."""
    db.add(AdminAuditLog(
        admin_id=admin.id,
        admin_name=admin.display_name or "",
        action=action,
        target=target,
        detail_json=json.dumps(detail, ensure_ascii=False, default=str),
    ))
    await db.flush()


async def _assigned_stage_codes_by_user(db: AsyncSession) -> dict[int, list[str]]:
    """Map user_id -> sorted stage codes the user handles in the published workflow version."""
    try:
        published = await config_service.get_published_version(db)
    except LookupError:
        return {}
    rows = (await db.execute(
        select(WorkflowStageRuleAssignee.user_id, WorkflowStageRule.stage_code)
        .join(WorkflowStageRule, WorkflowStageRule.id == WorkflowStageRuleAssignee.stage_rule_id)
        .where(WorkflowStageRule.workflow_version_id == published.id)
    )).all()
    mapping: dict[int, list[str]] = {}
    for user_id, stage_code in rows:
        mapping.setdefault(user_id, []).append(stage_code)
    return {user_id: sorted(set(codes)) for user_id, codes in mapping.items()}


@router.get("/config/stage-assignees", response_model=list[schemas.StageAssigneeOut])
async def list_stage_assignees(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    material_stages = [stage for stage in STAGES if not stage.is_approval]
    result = await db.execute(select(OrderStageAssignee))
    assignments: dict[str, list[int]] = {}
    for row in result.scalars():
        assignments.setdefault(row.stage_code, []).append(row.user_id)
    return [schemas.StageAssigneeOut(
        stage_code=stage.code, stage_name=stage.label, user_ids=assignments.get(stage.code, [])
    ) for stage in material_stages]


@router.put("/config/stage-assignees/{stage_code}", response_model=schemas.StageAssigneeOut)
async def update_stage_assignees(
    stage_code: str, body: schemas.StageAssigneeUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    stage = next((item for item in STAGES if item.code == stage_code and not item.is_approval), None)
    if stage is None:
        raise HTTPException(status_code=404, detail="资料节点不存在")
    user_ids = sorted(set(body.user_ids))
    if not user_ids:
        raise HTTPException(status_code=409, detail="资料节点至少需要一名处理人")
    count = await db.scalar(select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active == True))
    if count != len(user_ids):
        raise HTTPException(status_code=409, detail="包含不存在或已禁用的用户")
    await db.execute(delete(OrderStageAssignee).where(OrderStageAssignee.stage_code == stage_code))
    db.add_all([OrderStageAssignee(stage_code=stage_code, user_id=user_id) for user_id in user_ids])
    return schemas.StageAssigneeOut(stage_code=stage.code, stage_name=stage.label, user_ids=user_ids)


# ── User Management ────────────────────────────────────────

@router.get("/users", response_model=list[schemas.AdminUserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all users with their approver node assignments."""
    result = await db.execute(select(User).order_by(User.id))
    users = list(result.scalars().all())
    assigned_codes = await _assigned_stage_codes_by_user(db)

    out = []
    for u in users:
        # approver_node_ids comes from level_approvers (multi-level system).
        # Aggregate all (node_id, level_order) the user is bound to at active
        # versions so the UI can still show "responsible nodes" for context.
        r = await db.execute(
            select(NodeApprovalLevel.node_id)
            .join(LevelApprover, LevelApprover.level_id == NodeApprovalLevel.id)
            .where(LevelApprover.user_id == u.id, NodeApprovalLevel.is_active == 1)
            .distinct()
        )
        node_ids = sorted({row[0] for row in r.all()})
        out.append(schemas.AdminUserOut(
            id=u.id,
            wecom_userid=u.wecom_userid,
            display_name=u.display_name,
            role=u.role,
            is_active=u.is_active,
            wecom_status=u.wecom_status,
            can_create_orders=u.can_create_orders,
            approver_node_ids=node_ids,
            assigned_stage_codes=assigned_codes.get(u.id, []),
        ))
    return out


@router.put("/users/{user_id}", response_model=schemas.AdminUserOut)
async def update_user(
    user_id: int,
    body: schemas.AdminUserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update user role and active status.

    Note: per-node approver assignments are no longer editable here. To
    change who approves a node, use the multi-level workflow config
    (PUT /api/admin/config/nodes/{id}/edit). This endpoint now only
    manages user role and active flag; `approver_node_ids` in the
    payload is silently ignored for backward compat.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    before = {"role": user.role, "is_active": user.is_active, "can_create_orders": user.can_create_orders}
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.can_create_orders is not None:
        user.can_create_orders = body.can_create_orders

    await db.flush()
    await _write_audit(db, current_user, "user_update", f"user:{user.id}", {
        "before": before,
        "after": {"role": user.role, "is_active": user.is_active, "can_create_orders": user.can_create_orders},
    })

    # Re-read aggregated approver node IDs from level_approvers
    r = await db.execute(
        select(NodeApprovalLevel.node_id)
        .join(LevelApprover, LevelApprover.level_id == NodeApprovalLevel.id)
        .where(LevelApprover.user_id == user.id, NodeApprovalLevel.is_active == 1)
        .distinct()
    )
    node_ids = sorted({row[0] for row in r.all()})

    return schemas.AdminUserOut(
        id=user.id,
        wecom_userid=user.wecom_userid,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        wecom_status=user.wecom_status,
        can_create_orders=user.can_create_orders,
        approver_node_ids=node_ids,
        assigned_stage_codes=(await _assigned_stage_codes_by_user(db)).get(user.id, []),
    )


@router.put("/users/{user_id}/password", response_model=dict)
async def reset_user_password(
    user_id: int,
    body: schemas.AdminUserPasswordReset,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Reset a local account password without exposing its hash."""
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.password_hash = hash_password(body.password)
    await db.flush()
    return {"message": "密码已重置"}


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


# ── Config: Multi-Level Approval (Phase 2) ─────────────────
#
# Versioning model (Phase 6 — node-level versioning):
#   - The `version` column on node_approval_levels represents the
#     NODE's publish version at the time the level row was created.
#   - All active levels of the same node share the SAME version number
#     (they were created in the same "publish" event).
#   - When any change is made to a node (add/remove/edit level,
#     reorder, revert), the node's publish version is bumped (max+1)
#     and every active level is re-snapshotted at the new version.
#   - Old level rows stay in the DB (is_active=0) for audit/history.
#   - Running orders are bound to a snapshot via
#     order_current_levels.level_version; this is the node publish
#     version they entered with, so they continue using that snapshot
#     even after the node is re-published.
#   - Lookup of the "next/prev" level within a node uses the order's
#     snapshot version so in-flight orders see consistent config.

async def _bump_node_publish(db: AsyncSession, node_id: int) -> int:
    """Mark every currently active level of `node_id` as is_active=0
    and return the new publish version (max current version + 1).

    Uses ORM-level attribute mutation + flush so the in-memory state
    stays consistent with the DB. Does NOT call expire_all() to avoid
    greenlet errors when callers access attributes of pre-loaded
    objects after the bump.
    """
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == node_id,
            NodeApprovalLevel.is_active == 1,
        )
    )
    active_rows = list(r.scalars().all())
    max_v = max((row.version for row in active_rows), default=0)
    new_v = max_v + 1
    for row in active_rows:
        row.is_active = 0
    await db.flush()
    return new_v


async def _bump_node_publish_simple(db: AsyncSession, node_id: int) -> int:
    """Kept for backwards compatibility — same as _bump_node_publish
    since expire_all is no longer needed."""
    return await _bump_node_publish(db, node_id)


async def _create_level_at_version(
    db: AsyncSession, node_id: int, level_order: int, version: int,
    name: str, approval_mode: str, required_count: int,
    approver_user_ids: list[int],
) -> NodeApprovalLevel:
    """Create a new NodeApprovalLevel row + its level_approvers at the
    given publish version. Returns the created level."""
    new_level = NodeApprovalLevel(
        node_id=node_id, level_order=level_order, version=version,
        name=name or "", approval_mode=approval_mode,
        required_count=required_count,
    )
    db.add(new_level)
    await db.flush()
    for uid in approver_user_ids:
        db.add(LevelApprover(level_id=new_level.id, user_id=uid, version=version))
    await db.flush()
    return new_level


async def _snapshot_current_actives(
    db: AsyncSession, node_id: int
) -> list[dict]:
    """Read the current active level rows of `node_id` (before any
    mutation) into a list of plain dicts that can be re-created at a
    new publish version. Includes the approver user_ids.
    """
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == node_id,
            NodeApprovalLevel.is_active == 1,
        )
        .order_by(NodeApprovalLevel.level_order)
    )
    levels = list(r.scalars().all())
    out: list[dict] = []
    for lv in levels:
        r2 = await db.execute(
            select(LevelApprover.user_id)
            .where(
                LevelApprover.level_id == lv.id,
                LevelApprover.version == lv.version,
            )
            .order_by(LevelApprover.id)
        )
        approvers = [row[0] for row in r2.all()]
        out.append({
            "level_order": lv.level_order,
            "name": lv.name or "",
            "approval_mode": lv.approval_mode,
            "required_count": lv.required_count,
            "approver_user_ids": approvers,
        })
    return out


async def _publish_node_specs(
    db: AsyncSession, node_id: int, specs: list[dict], new_v: int
) -> list[NodeApprovalLevel]:
    """Create new level rows (and approvers) at `new_v` for every spec.
    Returns the list of created NodeApprovalLevel rows in level_order.
    """
    created: list[NodeApprovalLevel] = []
    for spec in specs:
        lv = await _create_level_at_version(
            db,
            node_id=node_id,
            level_order=spec["level_order"],
            version=new_v,
            name=spec.get("name", ""),
            approval_mode=spec["approval_mode"],
            required_count=spec["required_count"],
            approver_user_ids=spec["approver_user_ids"],
        )
        created.append(lv)
    await db.flush()
    await order_service.reconcile_orphan_orders_for_node(db, node_id)
    return created


async def _build_level_response(db: AsyncSession, level: NodeApprovalLevel) -> schemas.NodeLevelOut:
    """Helper: load a level with its approvers (matching its version) + user names."""
    r = await db.execute(
        select(LevelApprover, User.display_name)
        .join(User, LevelApprover.user_id == User.id)
        .where(
            LevelApprover.level_id == level.id,
            LevelApprover.version == level.version,
        )
        .order_by(LevelApprover.id)
    )
    approvers = [
        schemas.LevelApproverRef(id=row[0].id, user_id=row[0].user_id, user_name=row[1] or "")
        for row in r.all()
    ]
    return schemas.NodeLevelOut(
        id=level.id, node_id=level.node_id, level_order=level.level_order,
        version=level.version,
        name=level.name or "", approval_mode=level.approval_mode,
        required_count=level.required_count, approvers=approvers,
    )


async def _build_node_tree(db: AsyncSession, include_history: bool = False) -> schemas.NodeTreeOut:
    """Helper: build the full NodeTreeOut response (6 nodes with active levels).

    "Active" = the row with the largest version for each (node_id, level_order)
    that has is_active=1. Soft-deleted rows (is_active=0) are excluded from
    the `levels` array; they appear in `history` only if include_history=True.
    """
    r = await db.execute(
        select(NodeApprovalLevel).order_by(
            NodeApprovalLevel.node_id, NodeApprovalLevel.level_order, NodeApprovalLevel.version.desc()
        )
    )
    all_levels = list(r.scalars().all())
    grouped: dict[tuple[int, int], list[NodeApprovalLevel]] = {}
    for lv in all_levels:
        grouped.setdefault((lv.node_id, lv.level_order), []).append(lv)
    nodes_out = []
    for nid in sorted(NODES.keys()):
        active_levels = []
        history_levels = []
        level_orders = sorted({(lv.level_order) for lv in all_levels if lv.node_id == nid})
        for lo in level_orders:
            versions = grouped[(nid, lo)]
            # Active: first row that is_active=1
            active_row = next((v for v in versions if v.is_active == 1), None)
            if active_row:
                active_levels.append(await _build_level_response(db, active_row))
            if include_history:
                # History: all rows that are not the active one
                for v in versions:
                    if v is not active_row:
                        history_levels.append(await _build_level_response(db, v))
        nodes_out.append(schemas.NodeTreeNodeOut(
            node_id=nid, levels=active_levels, history=history_levels,
        ))
    return schemas.NodeTreeOut(nodes=nodes_out)


@router.get("/config/node-tree", response_model=schemas.NodeTreeOut)
async def get_node_tree(
    include_history: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Return all 6 nodes with their LATEST-version level config (for the flow editor).

    Pass ?include_history=true to also return a "history" array per node listing
    all older versions of each level (read-only, for inspection).
    """
    return await _build_node_tree(db, include_history)


@router.get("/config/node-levels/{level_id}/history", response_model=list[schemas.NodeLevelOut])
async def get_level_history(
    level_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Return ALL versions of the same logical level (same node_id + level_order)."""
    base = await db.get(NodeApprovalLevel, level_id)
    if not base:
        raise HTTPException(status_code=404, detail="级别不存在")
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(
            NodeApprovalLevel.node_id == base.node_id,
            NodeApprovalLevel.level_order == base.level_order,
        )
        .order_by(NodeApprovalLevel.version.desc())
    )
    versions = list(r.scalars().all())
    return [await _build_level_response(db, lv) for lv in versions]


@router.get("/config/nodes/{node_id}/history")
async def get_node_history(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Return node-level publish history: each row is a snapshot of the entire
    node at a given publish version. Groups ALL level rows sharing the same
    `version` into one snapshot entry. Useful for the "node version rollback"
    UI where users think in terms of "v15 of the node" rather than "L1 v15".
    """
    if node_id not in NODES:
        raise HTTPException(status_code=404, detail="节点不存在")
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(NodeApprovalLevel.node_id == node_id)
        .order_by(NodeApprovalLevel.version.desc(), NodeApprovalLevel.level_order)
    )
    rows = list(r.scalars().all())
    # Group by version
    by_version: dict[int, list[NodeApprovalLevel]] = {}
    for row in rows:
        by_version.setdefault(row.version, []).append(row)

    snapshots = []
    # Newest version first
    for v in sorted(by_version.keys(), reverse=True):
        levels = by_version[v]
        # The snapshot's "active" flag is OR over its members' is_active.
        is_current = any(lv.is_active == 1 for lv in levels)
        snapshots.append({
            "version": v,
            "is_current": is_current,
            "created_at": max(lv.created_at for lv in levels).isoformat() if levels else None,
            "levels": [await _build_level_response(db, lv) for lv in levels],
        })
    return snapshots


@router.post("/config/nodes/{node_id}/revert", response_model=schemas.NodeTreeOut)
async def revert_node_to_version(
    node_id: int,
    body: schemas.NodeRevertIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Revert the ENTIRE NODE to a previous publish version.

    Implementation: copy every level's content (name/mode/required_count/approvers)
    from the rows at `body.from_version` into a NEW publish (max+1). Other levels
    not present at `from_version` keep their current content.

    Old rows remain for audit. Running orders are unaffected.
    """
    if node_id not in NODES:
        raise HTTPException(status_code=404, detail="节点不存在")
    # Load all rows at the target version
    r = await db.execute(
        select(NodeApprovalLevel).where(
            NodeApprovalLevel.node_id == node_id,
            NodeApprovalLevel.version == body.from_version,
        ).order_by(NodeApprovalLevel.level_order)
    )
    old_rows = list(r.scalars().all())
    if not old_rows:
        raise HTTPException(status_code=404, detail=f"节点 {node_id} 在 v{body.from_version} 没有数据")

    # Build specs from old rows
    old_specs = []
    for old in old_rows:
        ra = await db.execute(
            select(LevelApprover.user_id).where(
                LevelApprover.level_id == old.id,
                LevelApprover.version == old.version,
            )
        )
        old_specs.append({
            "level_order": old.level_order,
            "name": old.name or "",
            "approval_mode": old.approval_mode,
            "required_count": old.required_count,
            "approver_user_ids": [row[0] for row in ra.all()],
        })

    # Snapshot current actives (full node snapshot)
    specs = await _snapshot_current_actives(db, node_id)
    # Replace content for level_orders present in old_rows
    old_orders = {s["level_order"] for s in old_specs}
    for old_spec in old_specs:
        # Find existing spec at same level_order, replace content; or append
        replaced = False
        for spec in specs:
            if spec["level_order"] == old_spec["level_order"]:
                spec["name"] = old_spec["name"]
                spec["approval_mode"] = old_spec["approval_mode"]
                spec["required_count"] = old_spec["required_count"]
                spec["approver_user_ids"] = old_spec["approver_user_ids"]
                replaced = True
                break
        if not replaced:
            specs.append(old_spec)
            specs.sort(key=lambda s: s["level_order"])

    # Bump node publish version
    new_v = await _bump_node_publish_simple(db, node_id)
    # Re-publish
    await _publish_node_specs(db, node_id, specs, new_v)
    return await _build_node_tree(db)


@router.post("/config/node-levels/{level_id}/revert", response_model=schemas.NodeLevelOut)
async def revert_level_to_version(
    level_id: int,
    body: schemas.LevelRevertIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Revert a level to a previous version's content by creating a new
    NODE-level publish (Phase 6).

    Implementation:
      - The whole node is re-published: the node's publish version is
        bumped (max+1) and every currently active level is re-snapshotted
        at the new version. The reverted level uses the old version's
        content (name/mode/required_count/approvers); all other levels
        keep their current content.
      - Old version rows remain for audit. Running orders are unaffected.
    """
    base = await db.get(NodeApprovalLevel, level_id)
    if not base:
        raise HTTPException(status_code=404, detail="级别不存在")
    # Capture values needed later (these are stable on the row we just loaded)
    base_node_id = base.node_id
    base_level_order = base.level_order
    old = await db.scalar(
        select(NodeApprovalLevel).where(
            NodeApprovalLevel.node_id == base.node_id,
            NodeApprovalLevel.level_order == base.level_order,
            NodeApprovalLevel.version == body.from_version,
        )
    )
    if not old:
        raise HTTPException(status_code=404, detail=f"版本 v{body.from_version} 不存在")

    # Load the target historical approvers
    r = await db.execute(
        select(LevelApprover.user_id)
        .where(
            LevelApprover.level_id == old.id,
            LevelApprover.version == old.version,
        )
    )
    old_user_ids = [row[0] for row in r.all()]

    # Snapshot current actives (before mutating) — use the captured value
    specs = await _snapshot_current_actives(db, base_node_id)

    # Replace the spec for the reverted level_order with the old content
    replaced = False
    for spec in specs:
        if spec["level_order"] == base_level_order:
            spec["name"] = old.name or ""
            spec["approval_mode"] = old.approval_mode
            spec["required_count"] = old.required_count
            spec["approver_user_ids"] = old_user_ids
            replaced = True
            break
    if not replaced:
        # The reverted level_order isn't currently active — add it as a new level
        specs.append({
            "level_order": base_level_order,
            "name": old.name or "",
            "approval_mode": old.approval_mode,
            "required_count": old.required_count,
            "approver_user_ids": old_user_ids,
        })
        specs.sort(key=lambda s: s["level_order"])

    # Bump node publish version (no expire_all — we still need base)
    new_v = await _bump_node_publish_simple(db, base_node_id)

    # Re-publish
    created_levels = await _publish_node_specs(db, base_node_id, specs, new_v)
    # Find the level we reverted to return
    target_level = next(lv for lv in created_levels if lv.level_order == base_level_order)
    return await _build_level_response(db, target_level)


@router.post("/config/nodes/{node_id}/edit", response_model=schemas.NodeTreeOut)
async def edit_entire_node(
    node_id: int,
    body: schemas.NodeEditIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Edit an entire node's level configuration as ONE atomic publish.

    Semantics (Phase 6 — node-level versioning):
      - The body lists the complete set of desired active levels for the node.
      - Every level in the body is re-created as a fresh row at a SINGLE new
        publish version `new_v = max(current active version) + 1` for this
        node. This means a "save" creates exactly one new version for the
        whole node, and all levels in that publish share the version number.
      - Levels that are present in the current active set but missing from
        the body are "removed" — their rows are kept (is_active=0) for audit.
        If any of those removed levels has in-flight orders, the request is
        rejected with 409.
      - Running orders at any level keep their (level_id, level_version)
        snapshot, so they continue using the version they entered with. New
        orders entering the node pick the latest publish (new_v).
    """
    if node_id not in NODES:
        raise HTTPException(status_code=404, detail="节点不存在")

    # 1. Load current active levels (one row per level_order, the active row)
    r = await db.execute(
        select(NodeApprovalLevel)
        .where(NodeApprovalLevel.node_id == node_id)
        .order_by(NodeApprovalLevel.level_order, NodeApprovalLevel.version.desc())
    )
    all_rows = list(r.scalars().all())
    active_by_order: dict[int, NodeApprovalLevel] = {}
    all_versions_by_id: dict[int, NodeApprovalLevel] = {row.id: row for row in all_rows}
    for row in all_rows:
        if row.is_active == 1 and row.level_order not in active_by_order:
            active_by_order[row.level_order] = row

    # 2. Validate body
    body_orders = [lv.level_order for lv in body.levels]
    if len(body_orders) != len(set(body_orders)):
        raise HTTPException(status_code=400, detail="levels 中 level_order 不能重复")

    # Auto-renumber level_order to 1..N based on array order.
    # This makes "delete L2" produce a body with level_orders [1,3,4] get
    # silently renumbered to [1,2,3] so callers don't have to think about it.
    for idx, lv in enumerate(body.levels):
        lv.level_order = idx + 1

    for lv in body.levels:
        if lv.level_id:
            if lv.level_id not in all_versions_by_id:
                raise HTTPException(
                    status_code=404, detail=f"level_id={lv.level_id} 不存在",
                )
            old = all_versions_by_id[lv.level_id]
            if old.node_id != node_id:
                raise HTTPException(
                    status_code=400, detail=f"level_id={lv.level_id} 不属于节点 {node_id}",
                )
        if lv.approval_mode not in ("sequential", "parallel"):
            raise HTTPException(status_code=400, detail="approval_mode 必须是 sequential 或 parallel")
        if not lv.approver_user_ids:
            raise HTTPException(status_code=400, detail=f"L{lv.level_order} 至少指定 1 名审批人")
        # Validate users exist
        ur = await db.execute(select(User.id).where(User.id.in_(lv.approver_user_ids)))
        valid = {row[0] for row in ur.all()}
        invalid = set(lv.approver_user_ids) - valid
        if invalid:
            raise HTTPException(status_code=400, detail=f"L{lv.level_order} 用户不存在: {sorted(invalid)}")
        rc = lv.required_count if lv.approval_mode == "parallel" else 1
        if rc < 1 or rc > len(lv.approver_user_ids):
            raise HTTPException(
                status_code=400,
                detail=f"L{lv.level_order} required_count 必须在 1..{len(lv.approver_user_ids)} 之间",
            )

    # 3. Reject if any removed (currently-active) level has in-flight orders
    submitted_orders = set(body_orders)
    removed_active_orders = [o for o in active_by_order if o not in submitted_orders]
    for order_num in removed_active_orders:
        old = active_by_order[order_num]
        inflight = await db.scalar(
            select(func.count(OrderCurrentLevel.order_id))
            .where(
                OrderCurrentLevel.current_level_id == old.id,
                OrderCurrentLevel.level_status == "in_progress",
            )
        )
        if inflight and inflight > 0:
            raise HTTPException(
                status_code=409, detail=f"L{order_num} 有 {inflight} 个运行订单，无法删除",
            )

    # 4. Bump the node's publish version (marks all current actives is_active=0)
    new_v = await _bump_node_publish(db, node_id)

    # 5. Re-create every level in the body at the single new publish version
    for lv in body.levels:
        await _create_level_at_version(
            db,
            node_id=node_id,
            level_order=lv.level_order,
            version=new_v,
            name=lv.name or "",
            approval_mode=lv.approval_mode,
            required_count=lv.required_count if lv.approval_mode == "parallel" else 1,
            approver_user_ids=lv.approver_user_ids,
        )

    await db.flush()
    await order_service.reconcile_orphan_orders_for_node(db, node_id)

    # 6. Return the updated tree
    return await _build_node_tree(db)


@router.post("/config/node-levels", response_model=schemas.NodeLevelOut)
async def create_node_level(
    body: schemas.NodeLevelIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Append a new level to a node as a node-level publish (Phase 6).

    The whole node is re-published: every currently active level is
    re-snapshotted at a new publish version, plus the new level is
    appended at the end. The new level is at the same publish version
    as all other active levels of the node.
    """
    if body.node_id not in NODES:
        raise HTTPException(status_code=404, detail="节点不存在")
    if body.approval_mode not in ("sequential", "parallel"):
        raise HTTPException(status_code=400, detail="approval_mode 必须是 sequential 或 parallel")
    if not body.approver_user_ids:
        raise HTTPException(status_code=400, detail="至少指定 1 名审批人")

    # Validate users exist
    r = await db.execute(select(User.id).where(User.id.in_(body.approver_user_ids)))
    valid = {row[0] for row in r.all()}
    invalid = set(body.approver_user_ids) - valid
    if invalid:
        raise HTTPException(status_code=400, detail=f"用户不存在: {sorted(invalid)}")

    rc = body.required_count if body.approval_mode == "parallel" else 1
    if rc < 1 or rc > len(body.approver_user_ids):
        raise HTTPException(
            status_code=400,
            detail=f"required_count 必须在 1..{len(body.approver_user_ids)} 之间",
        )

    # Snapshot existing active levels
    specs = await _snapshot_current_actives(db, body.node_id)
    # Append the new level
    next_order = (max((s["level_order"] for s in specs), default=0)) + 1
    specs.append({
        "level_order": next_order,
        "name": body.name or "",
        "approval_mode": body.approval_mode,
        "required_count": rc,
        "approver_user_ids": body.approver_user_ids,
    })

    # Bump node publish version + re-publish all
    new_v = await _bump_node_publish(db, body.node_id)
    created = await _publish_node_specs(db, body.node_id, specs, new_v)
    target = next(lv for lv in created if lv.level_order == next_order)
    return await _build_level_response(db, target)


@router.post("/config/node-levels/{level_id}/edit", response_model=schemas.NodeLevelOut)
async def edit_node_level(
    level_id: int,
    body: schemas.NodeLevelEditIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Edit a level as a node-level publish (Phase 6).

    The whole node is re-published: every currently active level is
    re-snapshotted at a new publish version. The targeted level uses
    the submitted config; all other levels keep their current content.
    Running orders are unaffected (their snapshot version is preserved).
    """
    r = await db.execute(select(NodeApprovalLevel).where(NodeApprovalLevel.id == level_id))
    old = r.scalar_one_or_none()
    if not old:
        raise HTTPException(status_code=404, detail="级别不存在")

    if body.approval_mode is not None and body.approval_mode not in ("sequential", "parallel"):
        raise HTTPException(status_code=400, detail="approval_mode 必须是 sequential 或 parallel")
    if not body.approver_user_ids:
        raise HTTPException(status_code=400, detail="至少指定 1 名审批人")

    r = await db.execute(select(User.id).where(User.id.in_(body.approver_user_ids)))
    valid = {row[0] for row in r.all()}
    invalid = set(body.approver_user_ids) - valid
    if invalid:
        raise HTTPException(status_code=400, detail=f"用户不存在: {sorted(invalid)}")

    # Snapshot current actives
    specs = await _snapshot_current_actives(db, old.node_id)
    # Find the spec for the edited level_order and apply the patch
    new_mode = body.approval_mode or old.approval_mode
    new_required = body.required_count if body.required_count is not None else old.required_count
    if new_mode == "sequential":
        new_required = 1
    if new_required < 1 or new_required > len(body.approver_user_ids):
        raise HTTPException(
            status_code=400,
            detail=f"required_count 必须在 1..{len(body.approver_user_ids)} 之间",
        )

    for spec in specs:
        if spec["level_order"] == old.level_order:
            spec["name"] = body.name if body.name is not None else spec["name"]
            spec["approval_mode"] = new_mode
            spec["required_count"] = new_required
            spec["approver_user_ids"] = list(body.approver_user_ids)
            break

    new_v = await _bump_node_publish(db, old.node_id)
    created = await _publish_node_specs(db, old.node_id, specs, new_v)
    target = next(lv for lv in created if lv.level_order == old.level_order)
    return await _build_level_response(db, target)


@router.delete("/config/node-levels/{level_id}", response_model=dict)
async def delete_node_level(
    level_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Delete a level as a node-level publish (Phase 6).

    The whole node is re-published at a new publish version without the
    targeted level. Subsequent level_orders are renumbered. Fails if any
    order currently sits at the targeted level.
    """
    r = await db.execute(select(NodeApprovalLevel).where(NodeApprovalLevel.id == level_id))
    level = r.scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="级别不存在")

    inflight = await db.scalar(
        select(func.count(OrderCurrentLevel.order_id))
        .where(
            OrderCurrentLevel.current_level_id == level_id,
            OrderCurrentLevel.level_status == "in_progress",
        )
    )
    if inflight and inflight > 0:
        raise HTTPException(
            status_code=409, detail=f"该级别有 {inflight} 个运行订单，无法删除",
        )

    # Snapshot current actives, drop the targeted one, renumber
    specs = await _snapshot_current_actives(db, level.node_id)
    specs = [s for s in specs if s["level_order"] != level.level_order]
    for idx, spec in enumerate(specs, start=1):
        spec["level_order"] = idx

    new_v = await _bump_node_publish(db, level.node_id)
    await _publish_node_specs(db, level.node_id, specs, new_v)
    return {"ok": True}


@router.post("/config/node-levels/{level_id}/approvers", response_model=schemas.NodeLevelOut)
async def add_level_approvers(
    level_id: int,
    body: schemas.LevelApproverAdd,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Add one or more approvers to an existing level's LATEST version.

    Adding to a non-latest version would be a no-op for running orders and
    confusing for the UI, so we reject it.
    """
    r = await db.execute(select(NodeApprovalLevel).where(NodeApprovalLevel.id == level_id))
    level = r.scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="级别不存在")
    if not body.user_ids:
        raise HTTPException(status_code=400, detail="user_ids 不能为空")

    # Only latest version is editable
    max_version = await db.scalar(
        select(func.max(NodeApprovalLevel.version))
        .where(
            NodeApprovalLevel.node_id == level.node_id,
            NodeApprovalLevel.level_order == level.level_order,
        )
    )
    if level.version != max_version:
        raise HTTPException(
            status_code=409,
            detail=f"该级别是 v{level.version}，请编辑最新版本 v{max_version}",
        )

    # Validate users
    r = await db.execute(select(User.id).where(User.id.in_(body.user_ids)))
    valid = {row[0] for row in r.all()}
    invalid = set(body.user_ids) - valid
    if invalid:
        raise HTTPException(status_code=400, detail=f"用户不存在: {sorted(invalid)}")

    # Check duplicates within this level+version
    existing = await db.execute(
        select(LevelApprover.user_id)
        .where(
            LevelApprover.level_id == level_id,
            LevelApprover.user_id.in_(body.user_ids),
            LevelApprover.version == level.version,
        )
    )
    dup = {row[0] for row in existing.all()}
    if dup:
        raise HTTPException(status_code=409, detail=f"用户 {sorted(dup)} 已在该级别")

    for uid in body.user_ids:
        db.add(LevelApprover(
            level_id=level_id, user_id=uid, version=level.version,
        ))
    await db.flush()

    return await _build_level_response(db, level)


@router.delete("/config/node-levels/{level_id}/approvers/{user_id}", response_model=dict)
async def remove_level_approver(
    level_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Remove a single approver from a level. Only operates on the LATEST version.

    Fails if any order currently sits at this level (would orphan the order).
    """
    r = await db.execute(
        select(LevelApprover).where(
            LevelApprover.level_id == level_id,
            LevelApprover.user_id == user_id,
        )
    )
    la = r.scalar_one_or_none()
    if not la:
        raise HTTPException(status_code=404, detail="绑定不存在")

    # Latest-version only
    r = await db.execute(select(NodeApprovalLevel).where(NodeApprovalLevel.id == level_id))
    level = r.scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="级别不存在")
    max_version = await db.scalar(
        select(func.max(NodeApprovalLevel.version))
        .where(
            NodeApprovalLevel.node_id == level.node_id,
            NodeApprovalLevel.level_order == level.level_order,
        )
    )
    if level.version != max_version or la.version != level.version:
        raise HTTPException(
            status_code=409,
            detail=f"该绑定属于 v{la.version}，最新版本为 v{max_version}，只能移除最新版本的审批人",
        )

    inflight = await db.scalar(
        select(func.count(OrderCurrentLevel.order_id))
        .where(
            OrderCurrentLevel.current_level_id == level_id,
            OrderCurrentLevel.level_status == "in_progress",
        )
    )
    if inflight and inflight > 0:
        raise HTTPException(
            status_code=409,
            detail=f"该级别有 {inflight} 个运行订单，禁止移除审批人",
        )

    await db.delete(la)
    await db.flush()
    return {"ok": True}


@router.post("/config/node-levels/reorder", response_model=schemas.NodeLevelOut)
async def reorder_node_level(
    body: schemas.LevelReorderIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Reorder a level within its node as a node-level publish (Phase 6).

    The whole node is re-published at a new publish version with the
    requested ordering. Fails if any order currently sits on any level
    of the node (preserves running orders' stable level_ids).
    """
    r = await db.execute(
        select(NodeApprovalLevel).where(NodeApprovalLevel.id == body.level_id)
    )
    level = r.scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="级别不存在")

    # Reject if any active order is sitting at ANY level of this node
    inflight = await db.scalar(
        select(func.count(OrderCurrentLevel.order_id))
        .where(
            OrderCurrentLevel.node_id == level.node_id,
            OrderCurrentLevel.level_status == "in_progress",
        )
    )
    if inflight and inflight > 0:
        raise HTTPException(status_code=409, detail="该节点有运行订单，无法重排")

    # Snapshot current actives
    specs = await _snapshot_current_actives(db, level.node_id)
    # Move the spec to the new position
    target_spec = next((s for s in specs if s["level_order"] == level.level_order), None)
    if not target_spec:
        raise HTTPException(status_code=404, detail="该级别不在当前节点配置中")
    new_order = max(1, min(body.new_level_order, len(specs)))
    if new_order != level.level_order:
        specs = [s for s in specs if s is not target_spec]
        specs.insert(new_order - 1, target_spec)
        for idx, spec in enumerate(specs, start=1):
            spec["level_order"] = idx

    new_v = await _bump_node_publish(db, level.node_id)
    created = await _publish_node_specs(db, level.node_id, specs, new_v)
    target = next(lv for lv in created if lv.level_order == new_order)
    return await _build_level_response(db, target)


# ── Versioned Workflow Administration ───────────────────────

_COMPLETION_MODE_TO_RUNTIME = {"manual": "manual", "erp": "erp", "automatic": "auto", "auto": "auto"}
_RECIPIENT_TYPES = {"assignee", "creator", "admin"}
_SLA_CALENDAR_MODES = {"natural", "working_day"}


def _stage_or_404(stage_code: str):
    stage = next((item for item in STAGES if item.code == stage_code), None)
    if stage is None:
        raise HTTPException(status_code=404, detail="节点不存在")
    return stage


def _to_workflow_version_out(version: WorkflowConfigVersion, warnings: list[str] | None = None) -> schemas.WorkflowVersionOut:
    return schemas.WorkflowVersionOut(
        id=version.id,
        version_no=version.version_no,
        status=version.status,
        created_by=version.created_by,
        published_by=version.published_by,
        created_at=version.created_at,
        published_at=version.published_at,
        warnings=warnings or [],
    )


def _to_stage_rule_out(rule: config_service.StageRuleInput) -> schemas.WorkflowStageRuleOut:
    stage = _stage_or_404(rule.stage_code)
    completion_modes = ["automatic" if mode == "auto" else mode for mode in sorted(rule.completion_modes)]
    return schemas.WorkflowStageRuleOut(
        stage_code=rule.stage_code,
        stage_name=stage.label,
        parent_node_id=stage.parent_node_id,
        enabled=rule.enabled,
        completion_modes=completion_modes,
        file_policy=rule.file_policy,
        requires_project_no=rule.requires_project_no,
        assignee_user_ids=sorted(rule.assignee_user_ids),
        complete_target_stage_codes=sorted(rule.complete_targets),
        reject_target_stage_codes=sorted(rule.reject_targets),
        special_target_stage_codes={key: sorted(value) for key, value in rule.special_targets.items()},
        reminder_recipients=sorted(rule.reminder_recipients),
    )


async def _to_workflow_detail_out(
    db: AsyncSession, version: WorkflowConfigVersion,
) -> schemas.WorkflowVersionDetailOut:
    rules = await config_service.list_version_rule_inputs(db, version.id)
    rules = await config_service.list_version_rule_inputs(db, version.id)
    version_out = _to_workflow_version_out(version).model_dump()
    version_out.pop("warnings", None)
    return schemas.WorkflowVersionDetailOut(
        **version_out,
        rules=[_to_stage_rule_out(rule) for rule in rules],
        warnings=_erp_pending_warnings(rules),
    )


def _erp_pending_warnings(rules: list[config_service.StageRuleInput]) -> list[str]:
    pending = config_service.erp_pending_stage_codes(rules)
    if not pending:
        return []
    labels = "、".join(_stage_or_404(code).label for code in pending)
    return [f"节点 {labels} 的完成方式依赖 ERP 同步，该能力尚未接入，当前仅管理员可代为完成这些节点。"]


async def _validate_active_assignees(db: AsyncSession, user_ids: set[int]) -> None:
    if not user_ids:
        return
    count = await db.scalar(
        select(func.count(User.id)).where(User.id.in_(user_ids), User.is_active.is_(True))
    )
    if count != len(user_ids):
        raise HTTPException(status_code=422, detail="处理人必须是已启用的系统用户")


async def _stage_rule_inputs_from_request(
    db: AsyncSession, rules: list[schemas.WorkflowStageRuleIn],
) -> list[config_service.StageRuleInput]:
    inputs: list[config_service.StageRuleInput] = []
    for rule in rules:
        runtime_modes: set[str] = set()
        for mode in rule.completion_modes:
            runtime_mode = _COMPLETION_MODE_TO_RUNTIME.get(mode)
            if runtime_mode is None:
                raise HTTPException(status_code=422, detail=f"节点 {rule.stage_code} 的完成方式无效")
            runtime_modes.add(runtime_mode)
        recipients = set(rule.reminder_recipients)
        if not recipients <= _RECIPIENT_TYPES:
            raise HTTPException(status_code=422, detail=f"节点 {rule.stage_code} 的提醒对象无效")
        assignee_ids = set(rule.assignee_user_ids)
        await _validate_active_assignees(db, assignee_ids)
        inputs.append(config_service.StageRuleInput(
            stage_code=rule.stage_code,
            enabled=rule.enabled,
            completion_modes=runtime_modes,
            file_policy=rule.file_policy,
            requires_project_no=rule.requires_project_no,
            complete_targets=set(rule.complete_target_stage_codes),
            reject_targets=set(rule.reject_target_stage_codes),
            special_targets={key: set(value) for key, value in rule.special_target_stage_codes.items()},
            reminder_recipients=recipients,
            assignee_user_ids=assignee_ids,
        ))
    return inputs


@router.get("/workflow/versions", response_model=list[schemas.WorkflowVersionOut])
async def list_workflow_versions(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    versions = (await db.execute(
        select(WorkflowConfigVersion).order_by(WorkflowConfigVersion.version_no.desc())
    )).scalars().all()
    return [_to_workflow_version_out(version) for version in versions]


@router.get("/workflow/draft", response_model=schemas.WorkflowVersionDetailOut)
async def get_workflow_draft(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    return await _to_workflow_detail_out(db, draft)


@router.put("/workflow/draft/rules", response_model=schemas.WorkflowVersionDetailOut)
async def replace_workflow_draft_rules(
    body: schemas.WorkflowDraftRulesUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    try:
        await config_service.replace_draft_rules(
            db,
            draft,
            await _stage_rule_inputs_from_request(db, body.rules),
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return await _to_workflow_detail_out(db, draft)


@router.post("/workflow/draft/publish", response_model=schemas.WorkflowVersionOut)
async def publish_workflow_draft(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    draft = await config_service.get_or_create_draft(db, admin)
    try:
        published = await config_service.publish_draft(db, draft, admin)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    rules = await config_service.list_version_rules(db, published.id)
    rule_inputs = await config_service.list_version_rule_inputs(db, published.id)
    await _write_audit(db, admin, "workflow_publish", f"workflow_version:{published.version_no}", {
        "version_id": published.id,
        "version_no": published.version_no,
        "rule_count": len(rules),
        "erp_pending_stages": config_service.erp_pending_stage_codes(rule_inputs),
    })
    return _to_workflow_version_out(published, warnings=_erp_pending_warnings(rule_inputs))


@router.get("/workflow/versions/{version_id}", response_model=schemas.WorkflowVersionDetailOut)
async def get_workflow_version(
    version_id: int,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    version = await db.get(WorkflowConfigVersion, version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="流程版本不存在")
    return await _to_workflow_detail_out(db, version)


async def _ensure_sla_rules(db: AsyncSession, admin: User) -> None:
    existing = {
        row.stage_code
        for row in (await db.execute(select(StageSlaRule.stage_code))).all()
    }
    for stage in STAGES:
        if stage.code not in existing:
            db.add(StageSlaRule(
                stage_code=stage.code,
                limit_minutes=480,
                calendar_mode="natural",
                first_remind_minutes=360,
                overdue_repeat_minutes=60,
                recipient_types_json=json.dumps(["assignee"], ensure_ascii=False),
                updated_by=admin.id,
            ))
    await db.flush()


def _parse_recipient_types(value: str | None) -> list[str]:
    try:
        result = json.loads(value or "[]")
    except json.JSONDecodeError:
        return []
    return [str(item) for item in result] if isinstance(result, list) else []


def _to_sla_rule_out(rule: StageSlaRule) -> schemas.StageSlaRuleOut:
    stage = _stage_or_404(rule.stage_code)
    return schemas.StageSlaRuleOut(
        stage_code=rule.stage_code,
        stage_name=stage.label,
        limit_minutes=rule.limit_minutes,
        calendar_mode=rule.calendar_mode,
        first_remind_minutes=rule.first_remind_minutes,
        overdue_repeat_minutes=rule.overdue_repeat_minutes,
        recipient_types=_parse_recipient_types(rule.recipient_types_json),
    )


@router.get("/sla-rules", response_model=list[schemas.StageSlaRuleOut])
async def list_sla_rules(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    await _ensure_sla_rules(db, admin)
    by_code = {
        row.stage_code: row
        for row in (await db.execute(select(StageSlaRule))).scalars().all()
    }
    return [_to_sla_rule_out(by_code[stage.code]) for stage in STAGES]


@router.put("/sla-rules/{stage_code}", response_model=schemas.StageSlaRuleOut)
async def update_sla_rule(
    stage_code: str,
    body: schemas.StageSlaRuleUpdate,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    _stage_or_404(stage_code)
    if body.calendar_mode not in _SLA_CALENDAR_MODES:
        raise HTTPException(status_code=422, detail="时限计算口径无效")
    if body.first_remind_minutes is not None and body.first_remind_minutes > body.limit_minutes:
        raise HTTPException(status_code=422, detail="首次提醒时间不能晚于节点时限")
    if not set(body.recipient_types) <= _RECIPIENT_TYPES:
        raise HTTPException(status_code=422, detail="提醒对象无效")
    await _ensure_sla_rules(db, admin)
    rule = await db.get(StageSlaRule, stage_code)
    before = {
        "limit_minutes": rule.limit_minutes,
        "calendar_mode": rule.calendar_mode,
        "first_remind_minutes": rule.first_remind_minutes,
        "overdue_repeat_minutes": rule.overdue_repeat_minutes,
        "recipient_types": _parse_recipient_types(rule.recipient_types_json),
    }
    rule.limit_minutes = body.limit_minutes
    rule.calendar_mode = body.calendar_mode
    rule.first_remind_minutes = body.first_remind_minutes
    rule.overdue_repeat_minutes = body.overdue_repeat_minutes
    rule.recipient_types_json = json.dumps(body.recipient_types, ensure_ascii=False)
    rule.updated_by = admin.id
    await db.flush()
    await _write_audit(db, admin, "sla_rule_update", f"stage:{stage_code}", {
        "before": before,
        "after": {
            "limit_minutes": rule.limit_minutes,
            "calendar_mode": rule.calendar_mode,
            "first_remind_minutes": rule.first_remind_minutes,
            "overdue_repeat_minutes": rule.overdue_repeat_minutes,
            "recipient_types": body.recipient_types,
        },
    })
    return _to_sla_rule_out(rule)


@router.get("/reminder-logs", response_model=schemas.ReminderLogPageOut)
async def list_reminder_logs(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(status_code=422, detail="分页参数无效")
    total = await db.scalar(select(func.count(StageReminderLog.id))) or 0
    rows = (await db.execute(
        select(StageReminderLog, Order, NotificationOutbox.status)
        .join(Order, Order.id == StageReminderLog.order_id)
        .outerjoin(NotificationOutbox, NotificationOutbox.id == StageReminderLog.outbox_id)
        .order_by(StageReminderLog.created_at.desc(), StageReminderLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).all()
    items = []
    for log, order, outbox_status in rows:
        stage = _stage_or_404(log.stage_code)
        recipients = _parse_recipient_types(log.recipients_json)
        items.append(schemas.ReminderLogOut(
            id=log.id,
            order_id=log.order_id,
            inquiry_no=order.inquiry_no,
            stage_code=log.stage_code,
            stage_name=stage.label,
            reminder_type=log.reminder_type,
            trigger_at=log.trigger_at,
            recipients=recipients,
            recipient_count=len(recipients),
            outbox_id=log.outbox_id,
            outbox_status=outbox_status,
            created_at=log.created_at,
        ))
    return schemas.ReminderLogPageOut(items=items, total=total, page=page, page_size=page_size)


@router.get("/wecom/status", response_model=schemas.WeComIntegrationStatusOut)
async def get_wecom_status(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    """Expose only integration prerequisites; no contact sync, OAuth or secrets."""
    return schemas.WeComIntegrationStatusOut(
        integration_state="pending",
        trusted_domain_required=True,
        https_required=True,
        callback_path="/api/auth/wecom/callback",
    )


@router.get("/erp/config", response_model=schemas.ErpConfigOut)
async def get_erp_config(
    db: AsyncSession = Depends(get_db), admin: User = Depends(require_admin),
):
    """Read-only ERP integration settings; credentials stay in environment variables."""
    settings = get_settings()
    return schemas.ErpConfigOut(
        erp_enabled=settings.erp_enabled,
        status_sync_interval_minutes=settings.erp_status_sync_interval_minutes,
        material_sync_interval_minutes=settings.erp_material_sync_interval_minutes,
        material_sync_scan_seconds=settings.erp_material_sync_scan_seconds,
        kingdee_configured=bool(settings.kingdee_base_url and settings.kingdee_username),
        kingdee_base_url=settings.kingdee_base_url,
        hint="修改配置请编辑部署环境变量（.env）后重启 backend 容器生效；账号密码不在此显示。",
    )
