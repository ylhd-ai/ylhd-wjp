import os
import unittest
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.datastructures import UploadFile

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import InquiryFile, Order
from app.workflow.inquiry_stages import PROJECT_FORM_SUPPLEMENT
from app.workflow.level_models import LevelApprover, NodeApprovalLevel, OrderStageAssignee


class InquiryWorkflowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _seed(self):
        async with self.sessions() as db:
            uploader = User(wecom_userid="uploader", display_name="上传人", password_hash="", role="approver")
            assignee = User(wecom_userid="assignee", display_name="处理人", password_hash="", role="approver")
            outsider = User(wecom_userid="outsider", display_name="其他人", password_hash="", role="approver")
            db.add_all([uploader, assignee, outsider])
            await db.flush()
            order = Order(
                order_no="PO-XJ-001",
                inquiry_no="XJ-001",
                customer_name="客户A",
                current_node_id=1,
                current_stage_code=PROJECT_FORM_SUPPLEMENT,
                status="pending",
                created_by=uploader.id,
            )
            db.add(order)
            await db.flush()
            db.add(OrderStageAssignee(stage_code=PROJECT_FORM_SUPPLEMENT, user_id=assignee.id))
            attachment = InquiryFile(
                order_id=order.id,
                original_name="立项单.xlsx",
                uploaded_by=uploader.id,
            )
            db.add(attachment)
            await db.commit()
            return order.id, uploader.id, assignee.id, outsider.id, attachment.id

    async def test_project_number_is_required_before_project_supplement_can_flow(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            with self.assertRaisesRegex(ValueError, "立项号"):
                await service.complete_inquiry_stage(db, order, assignee)

    async def test_project_supplement_assignee_can_save_project_number_and_flow(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            await service.update_project_no(db, order, assignee, "LX-202608-001")
            updated = await service.complete_inquiry_stage(db, order, assignee)
            self.assertEqual(updated.project_no, "LX-202608-001")
            self.assertEqual(updated.current_stage_code, "rd_material_confirm")

    async def test_only_current_stage_assignee_can_complete_the_stage(self):
        order_id, _, _, outsider_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            outsider = await db.get(User, outsider_id)
            with self.assertRaisesRegex(PermissionError, "当前资料节点"):
                await service.complete_inquiry_stage(db, order, outsider)

    async def test_current_stage_assignee_can_edit_empty_inquiry_attachments(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            self.assertTrue(await service.can_edit_inquiry_files(db, order, assignee))

    async def test_current_stage_assignee_receives_a_material_task(self):
        order_id, _, assignee_id, outsider_id, _ = await self._seed()
        async with self.sessions() as db:
            assignee = await db.get(User, assignee_id)
            outsider = await db.get(User, outsider_id)

            tasks = await service.get_my_tasks(db, assignee)
            outsider_tasks = await service.get_my_tasks(db, outsider)

            self.assertEqual(1, len(tasks))
            self.assertEqual("material", tasks[0]["task_type"])
            self.assertEqual(order_id, tasks[0]["order_id"])
            self.assertEqual(PROJECT_FORM_SUPPLEMENT, tasks[0]["stage_code"])
            self.assertEqual([], outsider_tasks)

    async def test_only_original_uploader_can_delete_an_attachment(self):
        _, uploader_id, assignee_id, _, attachment_id = await self._seed()
        async with self.sessions() as db:
            attachment = await db.get(InquiryFile, attachment_id)
            uploader = await db.get(User, uploader_id)
            assignee = await db.get(User, assignee_id)
            self.assertFalse(service.can_delete_inquiry_file(attachment, assignee))
            self.assertTrue(service.can_delete_inquiry_file(attachment, uploader))

    async def test_inquiry_creation_requires_number_customer_and_attachment(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="creator", display_name="发起人", password_hash="", role="approver", can_create_orders=True
            )
            approver = User(
                wecom_userid="inquiry-approver", display_name="Inquiry Approver", password_hash="", role="approver"
            )
            db.add_all([creator, approver])
            await db.flush()
            level = NodeApprovalLevel(
                node_id=1,
                level_order=1,
                version=1,
                name="Customer order review",
                approval_mode="sequential",
                required_count=1,
                is_active=1,
            )
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=approver.id, version=1))
            await db.flush()
            upload = UploadFile(filename="报价单.xlsx", file=BytesIO(b"xlsx-content"))
            with TemporaryDirectory() as temp_dir, patch(
                "app.orders.files.get_settings",
                return_value=SimpleNamespace(
                    inquiry_staging_root=temp_dir,
                    inquiry_archive_root=temp_dir,
                    inquiry_max_file_bytes=20 * 1024 * 1024,
                    inquiry_max_files=10,
                ),
            ):
                order = await service.create_inquiry(db, "XJ-NEW-001", "客户B", [upload], creator)
            self.assertEqual(order.inquiry_no, "XJ-NEW-001")
            self.assertEqual(order.current_stage_code, "bom_supplement")

    async def test_inquiry_creation_rejects_a_customer_order_with_only_the_creator_as_approver(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="self-review-inquiry",
                display_name="Self Review Inquiry",
                password_hash="",
                role="approver",
                can_create_orders=True,
            )
            db.add(creator)
            await db.flush()
            level = NodeApprovalLevel(
                node_id=1,
                level_order=1,
                version=1,
                name="Customer order review",
                approval_mode="sequential",
                required_count=1,
                is_active=1,
            )
            db.add(level)
            await db.flush()
            db.add(LevelApprover(level_id=level.id, user_id=creator.id, version=1))
            await db.flush()

            upload = UploadFile(filename="inquiry.xlsx", file=BytesIO(b"xlsx-content"))
            with TemporaryDirectory() as temp_dir, patch(
                "app.orders.files.get_settings",
                return_value=SimpleNamespace(
                    inquiry_staging_root=temp_dir,
                    inquiry_archive_root=temp_dir,
                    inquiry_max_file_bytes=20 * 1024 * 1024,
                    inquiry_max_files=10,
                ),
            ):
                with self.assertRaisesRegex(ValueError, "其他审批人"):
                    await service.create_inquiry(
                        db, "XJ-SELF-001", "Self Review Customer", [upload], creator
                    )
