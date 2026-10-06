"""Alembic migration environment (async)."""
import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from alembic import context

from app.db.session import Base
from app.auth.models import User, NodeTransition
from app.orders.models import (
    Order, OrderHistory, NotificationOutbox,
    InquiryEditorSession, InquiryFile, InquiryFileVersion, InquiryFileEvent, OrderArchive,
)
from app.erp.models import (
    ErpOrderBinding, ErpOrderSnapshot, ErpPlanOrderSnapshot, ErpSupplyDocumentSnapshot, ErpSyncRun,
)
from app.workflow.level_models import (
    OrderStageAssignee, OrderStageConfig,
)
from app.workflow.config_models import WorkflowStageRule, WorkflowStageRuleAssignee, StageSlaRule, StageReminderLog, ReminderEscalationSettings
from app.admin.models import AdminAuditLog
from app.personal_tasks.models import PersonalTask
from app.wecom.models import WeComEventLog, WeComUserLeaderRelation
from app.mes.models import MesOrderBinding, MesRouteSnapshot, MesProcedureSnapshot

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    from app.config import get_settings
    url = get_settings().database_url
    connectable = create_async_engine(url, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
