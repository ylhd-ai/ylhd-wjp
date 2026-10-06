"""Developer-admin business logic for technical runtime settings."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.developer.models import ErpRuntimeConfig


async def get_or_create_erp_runtime_config(db: AsyncSession) -> ErpRuntimeConfig:
    config = await db.scalar(select(ErpRuntimeConfig).where(ErpRuntimeConfig.id == 1))
    if config is not None:
        return config

    settings = get_settings()
    config = ErpRuntimeConfig(
        id=1,
        erp_enabled=settings.erp_enabled,
        status_sync_interval_minutes=settings.erp_status_sync_interval_minutes,
        material_sync_interval_minutes=settings.erp_material_sync_interval_minutes,
        material_sync_scan_seconds=settings.erp_material_sync_scan_seconds,
        mes_enabled=False,
        mes_sync_interval_minutes=5,
    )
    db.add(config)
    await db.flush()
    return config


async def update_erp_runtime_config(db: AsyncSession, actor_id: int, payload) -> ErpRuntimeConfig:
    config = await get_or_create_erp_runtime_config(db)
    config.erp_enabled = payload.erp_enabled
    config.status_sync_interval_minutes = payload.status_sync_interval_minutes
    config.material_sync_interval_minutes = payload.material_sync_interval_minutes
    config.material_sync_scan_seconds = payload.material_sync_scan_seconds
    mes_enabled = getattr(payload, "mes_enabled", None)
    mes_sync_interval_minutes = getattr(payload, "mes_sync_interval_minutes", None)
    if mes_enabled is not None:
        config.mes_enabled = mes_enabled
    if mes_sync_interval_minutes is not None:
        config.mes_sync_interval_minutes = mes_sync_interval_minutes
    config.updated_by = actor_id
    config.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()
    return config


async def get_mes_runtime_config(db: AsyncSession) -> ErpRuntimeConfig:
    return await get_or_create_erp_runtime_config(db)


async def update_mes_runtime_config(db: AsyncSession, actor_id: int, payload) -> ErpRuntimeConfig:
    config = await get_or_create_erp_runtime_config(db)
    config.mes_enabled = payload.mes_enabled
    config.mes_sync_interval_minutes = payload.mes_sync_interval_minutes
    config.updated_by = actor_id
    config.updated_at = datetime.now(UTC).replace(tzinfo=None)
    await db.flush()
    return config
