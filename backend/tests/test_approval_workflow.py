import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.middleware import require_approver
from app.auth.routes import hash_password, verify_password
from app.admin import routes as admin_routes, schemas as admin_schemas
from app.auth.models import NodeTransition, User
from app.db.session import Base
from app.orders import service
from app.orders import routes as order_routes
from app.orders.models import Approval, NotificationOutbox, Order, OrderHistory
from app.workflow.level_models import (
    LevelApprovalRecord,
    LevelApprover,
    NodeApprovalLevel,
    OrderCurrentLevel,
)
from app.workflow.graph import NODES
from app.notifications.templates import approval_notice


class ApprovalWorkflowTest(unittest.IsolatedAsyncioTestCase):
    async def test_workflow_and_notifications_use_current_business_node_labels(self):
        self.assertEqual("客户下单", NODES[1]["label"])
        self.assertEqual("出货财务复核", NODES[6]["label"])
        notice = approval_notice("XJ-TEST-001", 42, 6, "客户", 1)
        self.assertIn("出货财务复核", notice["description"])

    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _seed_current_level(self):
        async with self.sessions() as db:
            admin = User(
                wecom_userid="admin-test",
                display_name="Admin",
                password_hash="",
                role="admin",
            )
            creator = User(
                wecom_userid="creator-test",
                display_name="Creator",
                password_hash="",
                role="approver",
            )
            first = User(
                wecom_userid="first-test",
                display_name="First",
                password_hash="",
                role="approver",
            )
            second = User(
                wecom_userid="second-test",
                display_name="Second",
                password_hash="",
                role="approver",
            )
            viewer = User(
                wecom_userid="viewer-test",
                display_name="Viewer",
                password_hash="",
                role="viewer",
            )
            db.add_all([admin, creator, first, second, viewer])
            await db.flush()

            level1 = NodeApprovalLevel(
                node_id=1,
                level_order=1,
                version=1,
                name="Initial review",
                approval_mode="sequential",
                required_count=1,
                is_active=1,
            )
            level2 = NodeApprovalLevel(
                node_id=1,
                level_order=2,
                version=1,
                name="Supervisor review",
                approval_mode="sequential",
                required_count=1,
                is_active=1,
            )
            db.add_all([level1, level2])
            await db.flush()
            db.add_all([
                LevelApprover(level_id=level1.id, user_id=creator.id, version=1),
                LevelApprover(level_id=level1.id, user_id=first.id, version=1),
                LevelApprover(level_id=level1.id, user_id=viewer.id, version=1),
                LevelApprover(level_id=level2.id, user_id=second.id, version=1),
            ])

            order = Order(
                order_no="TEST-001",
                inquiry_no="XJ-TEST-001",
                project_no="LX-TEST-001",
                customer_name="Test customer",
                current_node_id=1,
                status="pending",
                version=1,
                created_by=creator.id,
            )
            db.add(order)
            await db.flush()
            db.add(OrderCurrentLevel(
                order_id=order.id,
                node_id=1,
                current_level_id=level1.id,
                level_version=1,
                level_status="in_progress",
                approved_count=0,
            ))
            await db.commit()
            return {
                "admin_id": admin.id,
                "creator_id": creator.id,
                "first_id": first.id,
                "second_id": second.id,
                "viewer_id": viewer.id,
                "order_id": order.id,
            }

    async def test_user_has_independent_order_entry_permission(self):
        self.assertTrue(hasattr(User, "can_create_orders"))

    async def test_admin_and_creator_cannot_approve_but_bound_viewer_can(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            admin = await db.get(User, ids["admin_id"])
            creator = await db.get(User, ids["creator_id"])
            first = await db.get(User, ids["first_id"])
            viewer = await db.get(User, ids["viewer_id"])

            self.assertFalse(await service.can_approve(db, admin, order))
            self.assertFalse(await service.can_approve(db, creator, order))
            self.assertTrue(await service.can_approve(db, first, order))
            self.assertTrue(await service.can_approve(db, viewer, order))

    async def test_require_approver_rejects_admin_but_allows_viewer(self):
        admin = User(
            wecom_userid="admin-middleware",
            display_name="admin",
            password_hash="",
            role="admin",
        )
        viewer = User(
            wecom_userid="viewer-middleware",
            display_name="viewer",
            password_hash="",
            role="viewer",
        )
        with self.assertRaises(HTTPException):
            await require_approver(admin)
        self.assertIs(viewer, await require_approver(viewer))

    async def test_actionable_queue_excludes_later_level_approver(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            second = await db.get(User, ids["second_id"])
            node_ids = await service._get_user_approver_node_ids(db, second.id)
            items, total = await service.list_orders(
                db,
                second,
                node_ids,
                page=1,
                page_size=100,
                status_filter="pending",
                my_nodes_only=True,
            )

            self.assertEqual([], items)
            self.assertEqual(0, total)


    async def test_create_order_requires_entry_permission(self):
        async with self.sessions() as db:
            user = User(wecom_userid="no-entry", display_name="No entry", password_hash="", role="approver", can_create_orders=False)
            db.add(user)
            await db.flush()
            with self.assertRaisesRegex(ValueError, "订单录入权限"):
                await service.create_order(db, {"customer_name": "Blocked customer", "amount": 100}, user)

    async def test_create_order_requires_active_initial_review(self):
        async with self.sessions() as db:
            user = User(wecom_userid="entry-no-level", display_name="Entry user", password_hash="", role="viewer", can_create_orders=True)
            db.add(user)
            await db.flush()
            with self.assertRaisesRegex(ValueError, "客户下单"):
                await service.create_order(db, {"customer_name": "No level customer", "amount": 100}, user)

    async def test_create_order_requires_enough_non_creator_approvers(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="entry-self-only", display_name="Entry user", password_hash="", role="approver", can_create_orders=True)
            db.add(creator)
            await db.flush()
            level = NodeApprovalLevel(node_id=1, level_order=1, version=1, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=creator.id, version=1))
            await db.flush()
            with self.assertRaisesRegex(ValueError, "其他审批人"):
                await service.create_order(db, {"customer_name": "Self approval customer", "amount": 100}, creator)

    async def test_viewer_counts_as_eligible_initial_reviewer(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="entry-creator", display_name="Creator", password_hash="", role="approver", can_create_orders=True)
            viewer = User(wecom_userid="entry-viewer", display_name="Viewer", password_hash="", role="viewer")
            db.add_all([creator, viewer])
            await db.flush()
            level = NodeApprovalLevel(node_id=1, level_order=1, version=1, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=viewer.id, version=1))
            await db.flush()
            order = await service.create_order(db, {"customer_name": "Viewer review", "amount": 100}, creator)
            self.assertEqual(creator.id, order.created_by)
            history = (await db.execute(
                select(OrderHistory).where(OrderHistory.order_id == order.id)
            )).scalars().all()
            self.assertEqual("订单创建", history[0].comment)


    async def test_reconcile_initializes_orphans_and_is_idempotent(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="orphan-creator", display_name="Creator", password_hash="", role="viewer", can_create_orders=True)
            approver = User(wecom_userid="orphan-approver", display_name="Approver", password_hash="", role="approver")
            db.add_all([creator, approver])
            await db.flush()
            level = NodeApprovalLevel(node_id=1, level_order=1, version=3, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=approver.id, version=3))
            order = Order(order_no="ORPHAN-001", customer_name="Orphan customer", current_node_id=1, status="pending", version=1, created_by=creator.id)
            db.add(order)
            await db.flush()
            first_count = await service.reconcile_orphan_orders_for_node(db, 1)
            second_count = await service.reconcile_orphan_orders_for_node(db, 1)
            current = await db.get(OrderCurrentLevel, order.id)
            self.assertEqual(1, first_count)
            self.assertEqual(0, second_count)
            self.assertEqual(level.id, current.current_level_id)
            self.assertEqual(3, current.level_version)

    async def test_reconcile_all_orphan_orders_repairs_pending_orders_once(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="repair-creator", display_name="Creator", password_hash="", role="viewer", can_create_orders=True)
            approver = User(wecom_userid="repair-approver", display_name="Approver", password_hash="", role="approver")
            db.add_all([creator, approver])
            await db.flush()
            level = NodeApprovalLevel(node_id=1, level_order=1, version=1, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=approver.id, version=1))
            order = Order(order_no="REPAIR-001", customer_name="Repair customer", current_node_id=1, status="pending", version=1, created_by=creator.id)
            db.add(order)
            await db.flush()

            first = await service.reconcile_all_orphan_orders(db)
            second = await service.reconcile_all_orphan_orders(db)

            current = await db.get(OrderCurrentLevel, order.id)
            self.assertEqual({1: 1}, first)
            self.assertEqual({}, second)
            self.assertEqual(level.id, current.current_level_id)

    async def test_admin_password_reset_replaces_the_previous_password(self):
        async with self.sessions() as db:
            admin = User(wecom_userid="reset-admin", display_name="Admin", password_hash=hash_password("old-password"), role="admin")
            user = User(wecom_userid="reset-user", display_name="User", password_hash=hash_password("old-password"), role="approver")
            db.add_all([admin, user])
            await db.flush()

            await admin_routes.reset_user_password(
                user.id,
                admin_schemas.AdminUserPasswordReset(password="123456"),
                db,
                admin,
            )

            self.assertTrue(verify_password("123456", user.password_hash))
            self.assertFalse(verify_password("old-password", user.password_hash))


    async def test_multi_level_approval_creates_approval_history_record(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["first_id"])

            await service.approve_order_at_level(db, order, approver, action="approve")
            record = await db.scalar(
                select(Approval).where(
                    Approval.order_id == order.id,
                    Approval.approver_id == approver.id,
                )
            )

            self.assertIsNotNone(record)
            self.assertEqual("approve", record.action)
            self.assertEqual(1, record.node_id)

    async def test_parallel_level_rejects_a_second_action_from_the_same_approver(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["first_id"])
            level = await db.get(NodeApprovalLevel, 1)
            level.approval_mode = "parallel"
            level.required_count = 2

            await service.approve_order_at_level(db, order, approver, action="approve")

            self.assertFalse(await service.can_approve(db, approver, order))
            with self.assertRaisesRegex(ValueError, "已完成当前级别审批"):
                await service.approve_order_at_level(db, order, approver, action="approve")

            records = (await db.execute(
                select(LevelApprovalRecord).where(
                    LevelApprovalRecord.order_id == order.id,
                    LevelApprovalRecord.level_id == level.id,
                    LevelApprovalRecord.user_id == approver.id,
                )
            )).scalars().all()
            current = await db.get(OrderCurrentLevel, order.id)
            self.assertEqual(1, len(records))
            self.assertEqual(1, current.approved_count)

    async def test_parallel_approver_can_act_again_after_same_node_restart(self):
        ids = await self._seed_current_level()
        first_round = datetime(2026, 8, 5, 9, 0, 0)
        restart = first_round + timedelta(minutes=10)
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["first_id"])
            db.add_all([
                LevelApprovalRecord(
                    order_id=order.id, level_id=1, user_id=approver.id,
                    action="approve", created_at=first_round,
                ),
                OrderHistory(
                    order_id=order.id, from_node=1, to_node=1,
                    action="reject", operator_id=approver.id, created_at=restart,
                ),
            ])
            await db.flush()

            self.assertTrue(await service.can_approve(db, approver, order))
    async def test_backfill_approval_history_recovers_existing_level_records(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            db.add(LevelApprovalRecord(
                order_id=ids["order_id"],
                level_id=1,
                user_id=ids["first_id"],
                action="approve",
            ))
            await db.flush()

            first_count = await service.backfill_approval_history(db)
            second_count = await service.backfill_approval_history(db)
            record = await db.scalar(
                select(Approval).where(
                    Approval.order_id == ids["order_id"],
                    Approval.approver_id == ids["first_id"],
                )
            )

            self.assertEqual(1, first_count)
            self.assertEqual(0, second_count)
            self.assertIsNotNone(record)
            self.assertEqual(1, record.node_id)
    async def test_final_level_defaults_to_first_target(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="route-creator", display_name="Creator", password_hash="", role="viewer")
            approver = User(wecom_userid="route-approver", display_name="Approver", password_hash="", role="approver")
            db.add_all([creator, approver])
            await db.flush()
            level1 = NodeApprovalLevel(node_id=1, level_order=1, version=1, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            level2 = NodeApprovalLevel(node_id=2, level_order=1, version=1, name="Technical review", approval_mode="sequential", required_count=1, is_active=1)
            db.add_all([level1, level2])
            await db.flush()
            db.add_all([LevelApprover(level_id=level1.id, user_id=approver.id, version=1), LevelApprover(level_id=level2.id, user_id=approver.id, version=1), NodeTransition(from_node=1, to_node=2)])
            order = Order(order_no="ROUTE-001", customer_name="Route customer", current_node_id=1, status="pending", version=1, created_by=creator.id)
            db.add(order)
            await db.flush()
            db.add(OrderCurrentLevel(order_id=order.id, node_id=1, current_level_id=level1.id, level_version=1, level_status="in_progress", approved_count=0))
            await db.flush()
            updated = await service.approve_order_at_level(
                db, order, approver, action="approve", target_node_id=None
            )
            self.assertEqual(2, updated.current_node_id)
            self.assertEqual("pending", updated.status)
    async def test_approval_flow_contains_nodes_levels_and_current_status(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            flow = await service.get_order_approval_flow(db, ids["order_id"])
            self.assertEqual(6, len(flow["nodes"]))
            self.assertEqual("current", flow["nodes"][0]["status"])
            self.assertEqual("pending", flow["nodes"][1]["status"])
            self.assertNotIn("levels", flow["nodes"][0])
            detail = await service.get_order_approval_node_detail(db, ids["order_id"], 1)
            self.assertEqual([1, 2], [level["level_order"] for level in detail["levels"]])
            self.assertEqual("First", detail["levels"][0]["approvers"][1]["name"])

    async def test_approval_flow_summary_marks_only_assigned_nodes_viewable(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            second = await db.get(User, ids["second_id"])
            node_two_level = NodeApprovalLevel(
                node_id=2, level_order=1, version=1, name="Node two",
                approval_mode="sequential", required_count=1, is_active=1,
            )
            db.add(node_two_level)
            await db.flush()
            db.add(LevelApprover(level_id=node_two_level.id, user_id=second.id, version=1))
            await db.flush()

            first = await db.get(User, ids["first_id"])
            viewer = await db.get(User, ids["viewer_id"])
            first_flow = await order_routes.get_approval_flow(ids["order_id"], db, first)
            viewer_flow = await order_routes.get_approval_flow(ids["order_id"], db, viewer)

            self.assertTrue(first_flow["nodes"][0]["can_view_detail"])
            self.assertFalse(first_flow["nodes"][1]["can_view_detail"])
            self.assertTrue(all(node["can_view_detail"] for node in viewer_flow["nodes"]))
            self.assertNotIn("levels", first_flow["nodes"][0])

    async def test_node_detail_rejects_unassigned_approver_and_allows_viewer(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            second = await db.get(User, ids["second_id"])
            node_two_level = NodeApprovalLevel(
                node_id=2, level_order=1, version=1, name="Node two",
                approval_mode="sequential", required_count=1, is_active=1,
            )
            db.add(node_two_level)
            await db.flush()
            db.add(LevelApprover(level_id=node_two_level.id, user_id=second.id, version=1))
            await db.flush()

            first = await db.get(User, ids["first_id"])
            viewer = await db.get(User, ids["viewer_id"])
            own_detail = await order_routes.get_approval_node_detail(ids["order_id"], 1, db, first)
            self.assertEqual(1, own_detail["node_id"])

            with self.assertRaises(HTTPException) as denied:
                await order_routes.get_approval_node_detail(ids["order_id"], 2, db, first)
            self.assertEqual(403, denied.exception.status_code)

            viewer_detail = await order_routes.get_approval_node_detail(ids["order_id"], 2, db, viewer)
            self.assertEqual(2, viewer_detail["node_id"])

    async def test_node_detail_groups_records_by_reentry_round(self):
        ids = await self._seed_current_level()
        first_round = datetime(2026, 8, 4, 8, 0, 0)
        second_round = first_round + timedelta(hours=1)
        async with self.sessions() as db:
            db.add_all([
                OrderHistory(
                    order_id=ids["order_id"], from_node=0, to_node=1,
                    action="submit", operator_id=ids["creator_id"], created_at=first_round,
                ),
                OrderHistory(
                    order_id=ids["order_id"], from_node=3, to_node=1,
                    action="reject", operator_id=ids["first_id"], created_at=second_round,
                ),
                LevelApprovalRecord(
                    order_id=ids["order_id"], level_id=1, user_id=ids["first_id"],
                    action="approve", comment="首次一级", created_at=first_round + timedelta(minutes=5),
                ),
                LevelApprovalRecord(
                    order_id=ids["order_id"], level_id=2, user_id=ids["second_id"],
                    action="approve", comment="首次二级", created_at=first_round + timedelta(minutes=10),
                ),
                LevelApprovalRecord(
                    order_id=ids["order_id"], level_id=1, user_id=ids["first_id"],
                    action="approve", comment="重审一级", created_at=second_round + timedelta(minutes=5),
                ),
                LevelApprovalRecord(
                    order_id=ids["order_id"], level_id=2, user_id=ids["second_id"],
                    action="approve", comment="重审二级", created_at=second_round + timedelta(minutes=10),
                ),
            ])
            await db.flush()

            detail = await service.get_order_approval_node_detail(db, ids["order_id"], 1)

            self.assertEqual([1, 2], [round_["round_number"] for round_ in detail["rounds"]])
            self.assertEqual("首次一级", detail["rounds"][0]["levels"][0]["records"][0]["comment"])
            self.assertEqual("重审一级", detail["rounds"][1]["levels"][0]["records"][0]["comment"])

    async def test_invalid_explicit_target_is_rejected(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="invalid-creator", display_name="Creator", password_hash="", role="viewer")
            approver = User(wecom_userid="invalid-approver", display_name="Approver", password_hash="", role="approver")
            db.add_all([creator, approver])
            await db.flush()
            level = NodeApprovalLevel(node_id=1, level_order=1, version=1, name="Initial review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add_all([LevelApprover(level_id=level.id, user_id=approver.id, version=1), NodeTransition(from_node=1, to_node=2)])
            order = Order(order_no="INVALID-ROUTE", customer_name="Invalid route", current_node_id=1, status="pending", version=1, created_by=creator.id)
            db.add(order)
            await db.flush()
            db.add(OrderCurrentLevel(order_id=order.id, node_id=1, current_level_id=level.id, level_version=1, level_status="in_progress", approved_count=0))
            await db.flush()
            with self.assertRaisesRegex(ValueError, "允许的流转"):
                await service.approve_order_at_level(db, order, approver, action="approve", target_node_id=3)

    async def test_final_node_completes_without_target(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="final-creator", display_name="Creator", password_hash="", role="viewer")
            approver = User(wecom_userid="final-approver", display_name="Approver", password_hash="", role="approver")
            db.add_all([creator, approver])
            await db.flush()
            level = NodeApprovalLevel(node_id=6, level_order=1, version=1, name="Final review", approval_mode="sequential", required_count=1, is_active=1)
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=approver.id, version=1))
            order = Order(order_no="FINAL-001", customer_name="Final", current_node_id=6, status="pending", version=1, created_by=creator.id)
            db.add(order)
            await db.flush()
            db.add(OrderCurrentLevel(order_id=order.id, node_id=6, current_level_id=level.id, level_version=1, level_status="in_progress", approved_count=0))
            await db.flush()
            updated = await service.approve_order_at_level(db, order, approver, action="approve", target_node_id=None)
            self.assertEqual("completed", updated.status)
            self.assertEqual(0, updated.current_node_id)

    async def test_entry_history_limits_ordinary_users_and_allows_viewers_all_orders(self):
        async with self.sessions() as db:
            owner = User(
                wecom_userid="entry-owner",
                display_name="Entry Owner",
                password_hash="",
                role="approver",
                can_create_orders=True,
            )
            other = User(
                wecom_userid="entry-other",
                display_name="Other Owner",
                password_hash="",
                role="approver",
                can_create_orders=True,
            )
            viewer = User(
                wecom_userid="entry-viewer-all",
                display_name="Viewer All",
                password_hash="",
                role="viewer",
            )
            db.add_all([owner, other, viewer])
            await db.flush()
            db.add_all([
                Order(order_no="PO-INTERNAL-001", inquiry_no="XJ-ENTRY-001", customer_name="Owner Customer", created_by=owner.id, current_node_id=1, status="pending"),
                Order(order_no="PO-INTERNAL-002", inquiry_no="XJ-ENTRY-002", customer_name="Other Customer", created_by=other.id, current_node_id=1, status="pending"),
            ])
            await db.commit()

            own_items, own_total = await service.get_entry_history(db, owner, page=1, page_size=20)
            all_items, all_total = await service.get_entry_history(db, viewer, page=1, page_size=20)

            self.assertEqual(1, own_total)
            self.assertEqual(["XJ-ENTRY-001"], [item["inquiry_no"] for item in own_items])
            self.assertEqual(2, all_total)
            self.assertEqual({"XJ-ENTRY-001", "XJ-ENTRY-002"}, {item["inquiry_no"] for item in all_items})

    async def test_entry_history_route_returns_paginated_response(self):
        """The entry-history route must not fall through without a response."""
        viewer = User(
            wecom_userid="entry-history-viewer",
            display_name="Entry History Viewer",
            password_hash="",
            role="viewer",
        )
        async with self.sessions() as db:
            db.add(viewer)
            await db.flush()
            db.add(Order(
                order_no="ENTRY-ROUTE-001",
                inquiry_no="XJ-ENTRY-ROUTE-001",
                customer_name="Route Customer",
                created_by=viewer.id,
                current_node_id=1,
                status="pending",
            ))
            await db.commit()

            response = await order_routes.entry_history(
                page=1,
                page_size=20,
                search=None,
                status=None,
                start_date=None,
                end_date=None,
                db=db,
                current_user=viewer,
            )

            self.assertEqual(1, response.total)
            self.assertEqual(["XJ-ENTRY-ROUTE-001"], [item.inquiry_no for item in response.items])
            self.assertFalse(hasattr(response.items[0], "order_no"))

    async def test_admin_is_forbidden_from_entry_history(self):
        admin = User(
            wecom_userid="entry-admin",
            display_name="Entry Admin",
            password_hash="",
            role="admin",
        )
        async with self.sessions() as db:
            with self.assertRaises(HTTPException) as context:
                await order_routes.entry_history(
                    page=1,
                    page_size=20,
                    search=None,
                    status=None,
                    start_date=None,
                    end_date=None,
                    db=db,
                    current_user=admin,
                )
            self.assertEqual(403, context.exception.status_code)

    async def test_approval_history_contains_node_and_multi_level_details(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["first_id"])

            await service.approve_order_at_level(db, order, approver, action="approve", comment="Initial passed")
            await db.commit()

            records, total = await service.get_my_approval_history(db, approver, page=1, page_size=20)

            self.assertEqual(1, total)
            self.assertEqual(1, len(records))
            self.assertEqual("LX-TEST-001", records[0]["project_no"])
            self.assertEqual("XJ-TEST-001", records[0]["inquiry_no"])
            self.assertNotIn("order_no", records[0])
            self.assertEqual("客户下单", records[0]["node_name"])
            self.assertEqual(1, records[0]["level_order"])
            self.assertEqual("Initial review", records[0]["level_name"])
            self.assertEqual("First", records[0]["approver_name"])
            self.assertEqual("approve", records[0]["action"])

    async def test_transition_history_returns_only_the_current_users_material_actions(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            first = await db.get(User, ids["first_id"])
            second = await db.get(User, ids["second_id"])
            order.inquiry_no = "XJ-TRANSITION-001"
            order.project_no = "LX-TRANSITION-001"
            db.add_all([
                OrderHistory(order_id=order.id, from_node=1, to_node=1, from_stage_code="project_form_supplement", to_stage_code="rd_material_confirm", action="stage_complete", operator_id=first.id, comment="补充立项单 -> 研发资料确认"),
                OrderHistory(order_id=order.id, from_node=1, to_node=1, from_stage_code="rd_material_confirm", to_stage_code="project_form_supplement", action="stage_reject", operator_id=first.id, comment="资料不完整"),
                OrderHistory(order_id=order.id, from_node=1, to_node=1, from_stage_code="bom_supplement", to_stage_code="final_price_confirm", action="stage_complete", operator_id=second.id, comment="其他人操作"),
                OrderHistory(order_id=order.id, from_node=1, to_node=1, action="project_update", operator_id=first.id, comment="不应显示"),
            ])
            await db.commit()

            records, total = await service.get_my_transition_history(db, first, page=1, page_size=20)

            self.assertEqual(2, total)
            self.assertEqual(["stage_reject", "stage_complete"], [record["action"] for record in records])
            self.assertTrue(all(record["inquiry_no"] == "XJ-TRANSITION-001" for record in records))
            self.assertTrue(all(record["project_no"] == "LX-TRANSITION-001" for record in records))
            self.assertEqual(["研发资料确认", "补充立项单"], [record["stage_name"] for record in records])
            self.assertTrue(all(record["operator_name"] == "First" for record in records))
            self.assertTrue(all("order_no" not in record for record in records))

    async def test_approval_history_endpoint_returns_paginated_response(self):
        ids = await self._seed_current_level()
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["first_id"])
            await service.approve_order_at_level(db, order, approver, action="approve")
            await db.commit()

            response = await order_routes.my_approval_records(
                page=1, page_size=20, db=db, current_user=approver
            )

            self.assertEqual(1, response.total)
            self.assertEqual(1, len(response.items))
            self.assertEqual(1, response.page)
            self.assertEqual(20, response.page_size)

    async def _seed_route(self, target_nodes):
        async with self.sessions() as db:
            creator = User(
                wecom_userid=f"route-creator-{len(target_nodes)}",
                display_name="Route creator",
                password_hash="",
                role="viewer",
            )
            approver = User(
                wecom_userid=f"route-approver-{len(target_nodes)}",
                display_name="Route approver",
                password_hash="",
                role="approver",
            )
            db.add_all([creator, approver])
            await db.flush()

            levels = [
                NodeApprovalLevel(
                    node_id=node_id,
                    level_order=1,
                    version=1,
                    name=f"Node {node_id}",
                    approval_mode="sequential",
                    required_count=1,
                    is_active=1,
                )
                for node_id in [1, *target_nodes]
            ]
            db.add_all(levels)
            await db.flush()
            db.add_all([
                LevelApprover(level_id=level.id, user_id=approver.id, version=1)
                for level in levels
            ])
            db.add_all([
                NodeTransition(from_node=1, to_node=node_id)
                for node_id in target_nodes
            ])

            order = Order(
                order_no=f"ROUTE-{len(target_nodes)}",
                customer_name="Route customer",
                current_node_id=1,
                status="pending",
                version=1,
                created_by=creator.id,
            )
            db.add(order)
            await db.flush()
            db.add(OrderCurrentLevel(
                order_id=order.id,
                node_id=1,
                current_level_id=levels[0].id,
                level_version=1,
                level_status="in_progress",
                approved_count=0,
            ))
            await db.commit()
            return {
                "order_id": order.id,
                "approver_id": approver.id,
                "level_ids": {level.node_id: level.id for level in levels},
            }

    async def test_approval_without_target_uses_first_configured_transition(self):
        ids = await self._seed_route([2, 3])
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["approver_id"])

            updated = await service.approve_order_at_level(
                db, order, approver, action="approve"
            )

            self.assertEqual(2, updated.current_node_id)

    async def test_explicit_forward_jump_records_skipped_nodes_in_flow(self):
        ids = await self._seed_route([2, 3])
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            approver = await db.get(User, ids["approver_id"])

            updated = await service.approve_order_at_level(
                db, order, approver, action="approve", target_node_id=3
            )

            self.assertEqual(3, updated.current_node_id)
            skip_rows = (await db.execute(
                select(OrderHistory).where(
                    OrderHistory.order_id == order.id,
                    OrderHistory.action == "skip",
                )
            )).scalars().all()
            self.assertEqual([2], [row.from_node for row in skip_rows])
            flow = await service.get_order_approval_flow(db, order.id)
            self.assertEqual("skipped", flow["nodes"][1]["status"])
            self.assertEqual("current", flow["nodes"][2]["status"])

    async def test_flow_derives_skipped_nodes_from_existing_forward_history(self):
        ids = await self._seed_route([2, 3])
        async with self.sessions() as db:
            order = await db.get(Order, ids["order_id"])
            order.current_node_id = 3
            db.add(OrderHistory(
                order_id=order.id,
                from_node=1,
                to_node=3,
                action="approve",
                operator_id=ids["approver_id"],
            ))
            await db.flush()

            flow = await service.get_order_approval_flow(db, order.id)

            self.assertEqual("skipped", flow["nodes"][1]["status"])
            self.assertEqual("current", flow["nodes"][2]["status"])

    async def test_rejection_without_target_returns_to_previous_node_level_one(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="previous-node-creator",
                display_name="Previous creator",
                password_hash="",
                role="viewer",
            )
            approver = User(
                wecom_userid="previous-node-approver",
                display_name="Previous approver",
                password_hash="",
                role="approver",
            )
            db.add_all([creator, approver])
            await db.flush()
            level1 = NodeApprovalLevel(
                node_id=1, level_order=1, version=1, name="Node 1",
                approval_mode="sequential", required_count=1, is_active=1,
            )
            level2 = NodeApprovalLevel(
                node_id=2, level_order=1, version=1, name="Node 2",
                approval_mode="sequential", required_count=1, is_active=1,
            )
            db.add_all([level1, level2])
            await db.flush()
            db.add_all([
                LevelApprover(level_id=level1.id, user_id=approver.id, version=1),
                LevelApprover(level_id=level2.id, user_id=approver.id, version=1),
                NodeTransition(from_node=1, to_node=2),
            ])
            order = Order(
                order_no="PREVIOUS-NODE-001",
                customer_name="Previous node order",
                current_node_id=2,
                status="pending",
                version=1,
                created_by=creator.id,
            )
            db.add(order)
            await db.flush()
            db.add(OrderHistory(
                order_id=order.id,
                from_node=1,
                to_node=2,
                action="approve",
                operator_id=approver.id,
            ))
            db.add(OrderCurrentLevel(
                order_id=order.id,
                node_id=2,
                current_level_id=level2.id,
                level_version=1,
                level_status="in_progress",
                approved_count=0,
            ))
            await db.flush()

            updated = await service.approve_order_at_level(
                db, order, approver, action="reject"
            )

            self.assertEqual(1, updated.current_node_id)
            self.assertEqual("pending", updated.status)
            current = await db.get(OrderCurrentLevel, order.id)
            self.assertEqual(level1.id, current.current_level_id)

if __name__ == "__main__":
    unittest.main()
