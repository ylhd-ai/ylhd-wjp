"""Technical account and runtime administration API."""
from sqlalchemy import func, select
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import require_developer_admin
from app.config import get_settings
from app.auth.models import User
from app.auth.routes import hash_password
from app.db.session import get_db
from app.developer import schemas, service
from app.wecom.client import WeComApiError, WeComClient
from app.wecom.models import WeComEventLog

router = APIRouter(prefix="/api/developer", tags=["开发者管理"])


def _to_user_out(user: User) -> schemas.DeveloperUserOut:
    return schemas.DeveloperUserOut(
        id=user.id,
        wecom_userid=user.wecom_userid,
        display_name=user.display_name,
        is_active=user.is_active,
        wecom_status=user.wecom_status,
        business_authorized=user.role in {"admin", "user", "viewer", "approver"},
    )


@router.get("/users", response_model=list[schemas.DeveloperUserOut])
async def list_users(db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    del developer
    result = await db.execute(select(User).order_by(User.id))
    return [_to_user_out(user) for user in result.scalars().all()]


@router.post("/users", response_model=schemas.DeveloperUserOut, status_code=201)
async def create_user(body: schemas.DeveloperUserCreate, db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    del developer
    existing = await db.scalar(select(User).where(User.wecom_userid == body.wecom_userid))
    if existing is not None:
        raise HTTPException(status_code=409, detail="系统账号已存在")
    user = User(wecom_userid=body.wecom_userid, display_name=body.display_name, password_hash=hash_password(body.password), role="user", is_active=True, wecom_status=1, can_create_orders=False)
    db.add(user)
    await db.flush()
    return _to_user_out(user)


@router.put("/users/{user_id}/status", response_model=schemas.DeveloperUserOut)
async def update_user_status(user_id: int, body: schemas.DeveloperUserStatusUpdate, db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == developer.id and not body.is_active:
        raise HTTPException(status_code=409, detail="不能停用当前开发者管理员账号")
    user.is_active = body.is_active
    await db.flush()
    return _to_user_out(user)


@router.put("/users/{user_id}/password", response_model=dict)
async def reset_user_password(user_id: int, body: schemas.DeveloperPasswordReset, db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    del developer
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.password_hash = hash_password(body.password)
    await db.flush()
    return {"message": "密码已重置"}


@router.get("/erp/config", response_model=schemas.DeveloperErpConfigOut)
async def get_erp_config(db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    del developer
    config = await service.get_or_create_erp_runtime_config(db)
    settings = get_settings()
    return schemas.DeveloperErpConfigOut(
        erp_enabled=config.erp_enabled,
        status_sync_interval_minutes=config.status_sync_interval_minutes,
        material_sync_interval_minutes=config.material_sync_interval_minutes,
        material_sync_scan_seconds=config.material_sync_scan_seconds,
        mes_enabled=config.mes_enabled,
        mes_sync_interval_minutes=config.mes_sync_interval_minutes,
        kingdee_configured=bool(settings.kingdee_base_url and settings.kingdee_username),
        kingdee_base_url=settings.kingdee_base_url,
        hint="运行参数保存后由后台调度器读取；金蝶账号和密码只从环境变量读取。",
    )


@router.put("/erp/config", response_model=schemas.DeveloperErpConfigOut)
async def update_erp_config(body: schemas.DeveloperErpConfigUpdate, db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    config = await service.update_erp_runtime_config(db, developer.id, body)
    settings = get_settings()
    return schemas.DeveloperErpConfigOut(
        erp_enabled=config.erp_enabled,
        status_sync_interval_minutes=config.status_sync_interval_minutes,
        material_sync_interval_minutes=config.material_sync_interval_minutes,
        material_sync_scan_seconds=config.material_sync_scan_seconds,
        mes_enabled=config.mes_enabled,
        mes_sync_interval_minutes=config.mes_sync_interval_minutes,
        kingdee_configured=bool(settings.kingdee_base_url and settings.kingdee_username),
        kingdee_base_url=settings.kingdee_base_url,
        hint="运行参数保存后由后台调度器读取；金蝶账号和密码只从环境变量读取。",
    )


def _to_mes_config_out(config) -> schemas.DeveloperMesConfigOut:
    settings = get_settings()
    return schemas.DeveloperMesConfigOut(
        mes_enabled=config.mes_enabled,
        mes_sync_interval_minutes=config.mes_sync_interval_minutes,
        mes_base_url=settings.mes_base_url,
        mes_configured=bool(settings.mes_base_url and settings.mes_access_key_id and settings.mes_access_key_secret),
        hint="MES access address and credentials are read only from environment variables; this page stores sync switch and interval.",
    )


@router.get("/mes/config", response_model=schemas.DeveloperMesConfigOut)
async def get_mes_config(db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    del developer
    config = await service.get_mes_runtime_config(db)
    return _to_mes_config_out(config)


@router.put("/mes/config", response_model=schemas.DeveloperMesConfigOut)
async def update_mes_config(body: schemas.DeveloperMesConfigUpdate, db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    config = await service.update_mes_runtime_config(db, developer.id, body)
    return _to_mes_config_out(config)

@router.get("/wecom/status", response_model=schemas.DeveloperWeComStatusOut)
async def get_wecom_status(db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    from app.wecom import service as wecom_service

    settings = get_settings()
    if not isinstance(db, AsyncSession):
        del developer
        return schemas.DeveloperWeComStatusOut(
            integration_state="configured" if settings.wecom_corpid and settings.wecom_secret else "pending",
            trusted_domain_required=True,
            https_required=True,
            callback_path="/api/wecom/callback",
            callback_configured=bool(settings.wecom_callback_token and settings.wecom_encoding_aes_key),
        )
    del developer
    pending_events = await db.scalar(select(func.count(WeComEventLog.id)).where(WeComEventLog.status == "received")) or 0
    failed_events = await db.scalar(select(func.count(WeComEventLog.id)).where(WeComEventLog.status == "failed")) or 0
    last_event_at = await db.scalar(select(func.max(WeComEventLog.received_at)))
    last_full_sync_at = await db.scalar(select(func.max(User.wecom_synced_at)))
    gaps = await wecom_service.get_handover_gaps(db)
    return schemas.DeveloperWeComStatusOut(
        integration_state="configured" if settings.wecom_corpid and settings.wecom_secret else "pending",
        trusted_domain_required=True,
        https_required=True,
        callback_path="/api/wecom/callback",
        callback_configured=bool(settings.wecom_callback_token and settings.wecom_encoding_aes_key),
        last_event_at=last_event_at,
        last_full_sync_at=last_full_sync_at,
        pending_events=pending_events,
        failed_events=failed_events,
        pending_handovers=len(gaps),
    )


@router.post("/users/sync", response_model=dict)
async def sync_users(db: AsyncSession = Depends(get_db), developer: User = Depends(require_developer_admin)):
    from app.wecom import service as wecom_service

    del developer
    try:
        async with WeComClient() as client:
            external_users = await client.list_users()
        result = await wecom_service.sync_users(db, external_users)
        return {**result.__dict__, "synced_at": result.synced_at.isoformat()}
    except WeComApiError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
