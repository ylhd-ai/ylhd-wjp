"""Regression tests for node-level workflow configuration."""
import json
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.orders.models import Order
from app.workflow import config_service
from app.workflow.inquiry_stages import BOM_SUPPLEMENT, INQUIRY_START, get_stage


class NodeLevelWorkflowConfigTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_node_config_defaults_reject_to_previous_stage(self):
        async with self.sessions() as db:
            admin = User(
                wecom_userid="node-config-admin",
                display_name="Node Config Admin",
                password_hash="",
                role="admin",
            )
            db.add(admin)
            await db.flush()

            rule = config_service.default_rule_for_stage(get_stage(BOM_SUPPLEMENT), admin.id)
            self.assertEqual({INQUIRY_START}, rule.reject_targets)

            first_rule = config_service.default_rule_for_stage(get_stage(INQUIRY_START), admin.id)
            self.assertEqual(set(), first_rule.reject_targets)

    async def test_existing_reject_target_is_preserved_when_saving_node(self):
        async with self.sessions() as db:
            admin = User(
                wecom_userid="node-config-admin-existing",
                display_name="Node Config Admin",
                password_hash="",
                role="admin",
            )
            db.add(admin)
            await db.flush()
            await config_service.ensure_stage_configs(db, admin)

            current = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            current.reject_targets = {"finance_reference_price"}
            await config_service.update_stage_rule(db, current)
            await db.commit()

            loaded = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            self.assertEqual({"finance_reference_price"}, loaded.reject_targets)

    async def test_manually_cleared_reject_target_is_not_repopulated(self):
        async with self.sessions() as db:
            admin = User(wecom_userid="node-config-admin-empty", display_name="Node Config Admin", password_hash="", role="admin")
            db.add(admin)
            await db.flush()
            await config_service.ensure_stage_configs(db, admin)
            current = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            current.reject_targets = set()
            await config_service.update_stage_rule(db, current)
            await config_service.ensure_stage_configs(db, admin)
            loaded = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            self.assertEqual(set(), loaded.reject_targets)

    async def test_existing_manual_node_without_assignee_defaults_to_admin(self):
        async with self.sessions() as db:
            admin = User(wecom_userid="node-config-admin-assignee", display_name="管理员", password_hash="", role="admin")
            db.add(admin)
            await db.flush()
            rule = config_service.default_rule_for_stage(get_stage(BOM_SUPPLEMENT), admin.id)
            rule.assignee_user_ids = set()
            db.add(config_service._rule_model(rule))
            await db.flush()

            await config_service.ensure_stage_configs(db, admin)
            loaded = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            self.assertEqual({admin.id}, loaded.assignee_user_ids)

    async def test_existing_order_reads_latest_node_config_without_version_snapshot(self):
        async with self.sessions() as db:
            admin = User(
                wecom_userid="node-config-admin-runtime",
                display_name="Node Config Admin",
                password_hash="",
                role="admin",
            )
            db.add(admin)
            await db.flush()
            await config_service.ensure_stage_configs(db, admin)
            order = Order(
                order_no="NODE-CONFIG-001",
                inquiry_no="XJ-NODE-CONFIG-001",
                customer_name="Customer",
                current_node_id=2,
                current_stage_code=BOM_SUPPLEMENT,
                status="in_progress",
                created_by=admin.id,
            )
            db.add(order)
            await db.flush()

            current = await config_service.get_stage_rule(db, BOM_SUPPLEMENT)
            current.complete_targets = {"finance_reference_price"}
            await config_service.update_stage_rule(db, current)
            await db.commit()

            runtime = await config_service.get_order_stage_rule(db, order)
            self.assertEqual({"finance_reference_price"}, runtime.complete_targets)
