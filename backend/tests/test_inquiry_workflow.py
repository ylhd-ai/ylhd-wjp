import json
import os
import unittest
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select
from starlette.datastructures import UploadFile

from app.auth.models import User
from app.db.session import Base
from app.orders import service
from app.orders.models import InquiryEditorSession, InquiryFile, Order, OrderHistory
from app.workflow.config_models import (
    WorkflowConfigVersion, WorkflowStageRule, WorkflowStageRuleAssignee,
)
from app.workflow.inquiry_stages import (
    BOM_SUPPLEMENT,
    FINAL_PRICE_CONFIRM,
    FINANCE_REFERENCE_PRICE,
    PROJECT_FORM_SUPPLEMENT,
    STAGES,
    get_previous_material_stage,
)



class InquiryWorkflowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            admin = User(wecom_userid="seed-admin", display_name="Seed Admin", password_hash="", role="admin")
            db.add(admin)
            await db.flush()
            version = WorkflowConfigVersion(
                version_no=1, status="published", created_by=admin.id, published_by=admin.id,
            )
            db.add(version)
            await db.flush()
            for stage in STAGES:
                previous = get_previous_material_stage(stage.code)
                reject_target = previous.code if previous is not None else stage.code
                db.add(WorkflowStageRule(
                    workflow_version_id=version.id,
                    stage_code=stage.code,
                    completion_modes='["manual"]',
                    file_policy="edit" if stage.allows_material_files else "none",
                    requires_project_no=stage.project_no_required,
                    complete_targets_json=json.dumps([stage.next_code] if stage.next_code else []),
                    reject_targets_json=json.dumps([reject_target]),
                ))
            await db.commit()

    async def _assign_stage(self, db, stage_code: str, user_id: int) -> None:
        """Grant a user the versioned-rule handler role of a stage."""
        rule = (await db.execute(
            select(WorkflowStageRule).where(WorkflowStageRule.stage_code == stage_code)
        )).scalar_one()
        db.add(WorkflowStageRuleAssignee(stage_rule_id=rule.id, user_id=user_id))

    async def asyncTearDown(self):
        await self.engine.dispose()

    def test_finance_reference_price_stage_is_inserted_before_customer_price(self):
        codes = [stage.code for stage in STAGES]
        finance_stage = next(stage for stage in STAGES if stage.code == FINANCE_REFERENCE_PRICE)
        customer_price_stage = next(stage for stage in STAGES if stage.code == FINAL_PRICE_CONFIRM)

        self.assertEqual(FINANCE_REFERENCE_PRICE, codes[codes.index(BOM_SUPPLEMENT) + 1])
        self.assertEqual(FINAL_PRICE_CONFIRM, codes[codes.index(FINANCE_REFERENCE_PRICE) + 1])
        self.assertEqual("财务提供参考报价", finance_stage.label)
        self.assertEqual("客户确认报价", customer_price_stage.label)
        self.assertEqual(FINANCE_REFERENCE_PRICE, get_previous_material_stage(FINAL_PRICE_CONFIRM).code)

    async def test_bom_supplement_flows_through_finance_reference_price_before_customer_price(self):
        async with self.sessions() as db:
            creator = User(wecom_userid="price-creator", display_name="Creator", password_hash="", role="viewer")
            bom_user = User(wecom_userid="price-bom", display_name="BOM", password_hash="", role="viewer")
            finance_user = User(wecom_userid="price-finance", display_name="Finance", password_hash="", role="viewer")
            db.add_all([creator, bom_user, finance_user])
            await db.flush()
            order = Order(order_no="PRICE-STAGE-001", inquiry_no="XJ-PRICE-001", customer_name="Price Customer", current_node_id=1, current_stage_code=BOM_SUPPLEMENT, status="pending", created_by=creator.id)
            db.add(order)
            await self._assign_stage(db, BOM_SUPPLEMENT, bom_user.id)
            await self._assign_stage(db, FINANCE_REFERENCE_PRICE, finance_user.id)
            await db.flush()

            updated = await service.complete_inquiry_stage(db, order, bom_user)
            self.assertEqual(FINANCE_REFERENCE_PRICE, updated.current_stage_code)
            updated = await service.complete_inquiry_stage(db, order, finance_user)
            self.assertEqual(FINAL_PRICE_CONFIRM, updated.current_stage_code)
    async def _seed(self):
        async with self.sessions() as db:
            uploader = User(wecom_userid="uploader", display_name="上传人", password_hash="", role="viewer")
            assignee = User(wecom_userid="assignee", display_name="处理人", password_hash="", role="viewer")
            outsider = User(wecom_userid="outsider", display_name="其他人", password_hash="", role="viewer")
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
            await self._assign_stage(db, PROJECT_FORM_SUPPLEMENT, assignee.id)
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
        self.assertEqual(updated.current_stage_code, "product_bom_created")

    async def test_project_number_cannot_be_saved_as_blank(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            with self.assertRaisesRegex(ValueError, "立项号不能为空"):
                await service.update_project_no(db, order, assignee, "  ")
    async def test_only_current_stage_assignee_can_complete_the_stage(self):
        order_id, _, _, outsider_id, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            outsider = await db.get(User, outsider_id)
            with self.assertRaisesRegex(PermissionError, "当前资料节点"):
                await service.complete_inquiry_stage(db, order, outsider)

    async def test_current_material_assignee_can_reject_to_the_previous_material_stage(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            await self._assign_stage(db, "project_form_submit", assignee.id)
            await db.flush()

            updated = await service.reject_inquiry_stage(db, order, assignee, "立项单资料不完整")

            self.assertEqual("project_form_submit", updated.current_stage_code)
            self.assertEqual(2, updated.current_node_id)
            history = await db.scalar(select(OrderHistory).where(OrderHistory.order_id == order.id))
            self.assertEqual("stage_reject", history.action)
            self.assertEqual(PROJECT_FORM_SUPPLEMENT, history.from_stage_code)
            self.assertEqual("project_form_submit", history.to_stage_code)
            self.assertEqual("立项单资料不完整", history.comment)

    async def test_first_material_assignee_can_reject_with_reason_and_remain_at_first_stage(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            order.current_stage_code = "inquiry_start"
            order.current_node_id = 1
            assignee = await db.get(User, assignee_id)
            await self._assign_stage(db, "inquiry_start", assignee.id)
            await db.flush()

            updated = await service.reject_inquiry_stage(db, order, assignee, "询案资料需要补充")

            self.assertEqual("inquiry_start", updated.current_stage_code)
            history = await db.scalar(select(OrderHistory).where(OrderHistory.order_id == order.id).order_by(OrderHistory.id.desc()))
            self.assertEqual("stage_reject", history.action)
            self.assertEqual("询案资料需要补充", history.comment)

    async def test_material_stage_reject_requires_reason_and_previous_material_stage(self):
        order_id, _, assignee_id, _, _ = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            with self.assertRaisesRegex(ValueError, "驳回原因"):
                await service.reject_inquiry_stage(db, order, assignee, "")

            order.current_stage_code = BOM_SUPPLEMENT
            order.current_node_id = 1
            await self._assign_stage(db, BOM_SUPPLEMENT, assignee.id)
            await db.flush()
            await service.reject_inquiry_stage(db, order, assignee, "缺少初始资料")
            self.assertEqual(BOM_SUPPLEMENT, order.current_stage_code)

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
            self.assertEqual("stage", tasks[0]["task_type"])
            self.assertEqual(order_id, tasks[0]["order_id"])
            self.assertEqual(PROJECT_FORM_SUPPLEMENT, tasks[0]["stage_code"])
            self.assertEqual([], outsider_tasks)

    async def test_material_stage_cannot_flow_while_an_online_editor_is_open(self):
        order_id, _, assignee_id, _, attachment_id = await self._seed()
        async with self.sessions() as db:
            order = await db.get(Order, order_id)
            assignee = await db.get(User, assignee_id)
            db.add(InquiryEditorSession(
                order_id=order.id,
                file_id=attachment_id,
                document_key="inquiry-1-test-key",
                is_open=True,
                has_unsaved_changes=True,
            ))
            await db.flush()

            with self.assertRaisesRegex(ValueError, "在线编辑"):
                await service.complete_inquiry_stage(db, order, assignee)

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
                wecom_userid="creator", display_name="发起人", password_hash="", role="viewer", can_create_orders=True
            )
            db.add(creator)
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
            self.assertEqual(order.current_stage_code, "inquiry_start")

    async def test_inquiry_creation_does_not_require_a_legacy_approval_level(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="self-review-inquiry",
                display_name="Self Review Inquiry",
                password_hash="",
                role="viewer",
                can_create_orders=True,
            )
            db.add(creator)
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
                order = await service.create_inquiry(
                    db, "XJ-SELF-001", "Self Review Customer", [upload], creator
                )
            self.assertEqual("inquiry_start", order.current_stage_code)

    async def test_inquiry_creation_accepts_optional_customer_fields(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="optional-fields-creator",
                display_name="Optional Fields",
                password_hash="",
                role="viewer",
                can_create_orders=True,
            )
            db.add(creator)
            await db.flush()
            upload = UploadFile(filename="optional.xlsx", file=BytesIO(b"xlsx-content"))
            with TemporaryDirectory() as temp_dir, patch(
                "app.orders.files.get_settings",
                return_value=SimpleNamespace(
                    inquiry_staging_root=temp_dir,
                    inquiry_archive_root=temp_dir,
                    inquiry_max_file_bytes=20 * 1024 * 1024,
                    inquiry_max_files=10,
                ),
            ):
                order = await service.create_inquiry(
                    db,
                    "XJ-OPTIONAL-001",
                    "可选字段客户",
                    [upload],
                    creator,
                    customer_level="  A级客户 ",
                    quantity=12.5,
                )
            self.assertEqual("A级客户", order.customer_level)
            self.assertEqual(12.5, order.quantity)

    async def test_inquiry_creation_allows_optional_customer_fields_to_be_omitted(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="optional-fields-omitted",
                display_name="Optional Fields Omitted",
                password_hash="",
                role="viewer",
                can_create_orders=True,
            )
            db.add(creator)
            await db.flush()
            upload = UploadFile(filename="omitted.xlsx", file=BytesIO(b"xlsx-content"))
            with TemporaryDirectory() as temp_dir, patch(
                "app.orders.files.get_settings",
                return_value=SimpleNamespace(
                    inquiry_staging_root=temp_dir,
                    inquiry_archive_root=temp_dir,
                    inquiry_max_file_bytes=20 * 1024 * 1024,
                    inquiry_max_files=10,
                ),
            ):
                order = await service.create_inquiry(
                    db,
                    "XJ-OPTIONAL-002",
                    "未填写等级客户",
                    [upload],
                    creator,
                )
            self.assertIsNone(order.customer_level)
            self.assertIsNone(order.quantity)

    async def test_inquiry_creation_rejects_negative_quantity(self):
        async with self.sessions() as db:
            creator = User(
                wecom_userid="negative-quantity-creator",
                display_name="Negative Quantity",
                password_hash="",
                role="viewer",
                can_create_orders=True,
            )
            db.add(creator)
            await db.flush()
            upload = UploadFile(filename="negative.xlsx", file=BytesIO(b"xlsx-content"))
            with TemporaryDirectory() as temp_dir, patch(
                "app.orders.files.get_settings",
                return_value=SimpleNamespace(
                    inquiry_staging_root=temp_dir,
                    inquiry_archive_root=temp_dir,
                    inquiry_max_file_bytes=20 * 1024 * 1024,
                    inquiry_max_files=10,
                ),
            ):
                with self.assertRaisesRegex(ValueError, "数量不能小于0"):
                    await service.create_inquiry(
                        db,
                        "XJ-NEGATIVE-001",
                        "负数客户",
                        [upload],
                        creator,
                        quantity=-1,
                    )
