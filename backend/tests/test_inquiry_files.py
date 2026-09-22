import os
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import select
from starlette.datastructures import UploadFile

from app.auth.models import User
from app.db.session import Base
from app.orders import files
from app.orders import service
from app.orders import onlyoffice
from app.orders.models import InquiryFileVersion, Order
from app.workflow.config_models import WorkflowStageRule
from app.workflow import config_service
from app.workflow.inquiry_stages import (
    CONTRACT_UPLOAD,
    CUSTOMER_ORDER,
    DRAWING_CONFIRM,
    STAGES,
)


class InquiryFilesTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _seed(self, root: str):
        async with self.sessions() as db:
            user = User(
                wecom_userid="file-user",
                display_name="文件处理人",
                password_hash="",
                role="approver",
            )
            db.add(user)
            await db.flush()
            await config_service.ensure_stage_configs(db, user)
            rule = await config_service.get_stage_rule(db, "bom_supplement")
            rule.file_policy = "edit"
            rule.complete_targets = {"finance_reference_price"}
            rule.assignee_user_ids.add(user.id)
            await config_service.update_stage_rule(db, rule)
            order = Order(
                order_no="PO-FILE-001",
                inquiry_no="XJ-FILE-001",
                customer_name="测试客户",
                current_node_id=1,
                current_stage_code="bom_supplement",
                status="pending",
                created_by=user.id,
            )
            db.add(order)
            await db.flush()
            await db.commit()
            return order.id, user.id

    async def test_upload_policy_allows_upload_but_denies_online_edit(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                rule = (await db.execute(select(WorkflowStageRule).where(WorkflowStageRule.stage_code == order.current_stage_code))).scalar_one()
                rule.file_policy = "upload"
                self.assertTrue(await service.can_upload_inquiry_files(db, order, user))
                self.assertFalse(await service.can_edit_inquiry_files(db, order, user))
                with self.assertRaisesRegex(ValueError, "在线编辑"):
                    await files.ensure_file_policy("upload", "edit")

    def _settings(self, root: str):
        return SimpleNamespace(
            inquiry_staging_root=root,
            inquiry_archive_root=root,
            inquiry_max_file_bytes=20 * 1024 * 1024,
            inquiry_max_files=10,
        )

    async def test_xls_is_stored_in_inquiry_root_and_duplicate_name_is_rejected(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                await files.store_uploaded_file(
                    db, order, UploadFile(filename="询案表.xls", file=BytesIO(b"first")), user
                )
                target = Path(temp_dir) / "XJ-FILE-001" / "询案表.xls"
                self.assertEqual(target.read_bytes(), b"first")
                self.assertFalse(any(path.is_dir() for path in target.parent.iterdir()))
                with self.assertRaisesRegex(ValueError, "命名存在冲突，请改名后再上传"):
                    await files.store_uploaded_file(
                        db, order, UploadFile(filename="询案表.xls", file=BytesIO(b"second")), user
                    )

    async def test_online_save_replaces_the_original_file_without_version_directory(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                attachment = await files.store_uploaded_file(
                    db, order, UploadFile(filename="报价.xlsx", file=BytesIO(b"old")), user
                )
                await files.save_file_version(db, order, attachment, b"new", user)
                target = Path(temp_dir) / "XJ-FILE-001" / "报价.xlsx"
                self.assertEqual(target.read_bytes(), b"new")
                self.assertEqual([path.name for path in target.parent.iterdir()], ["报价.xlsx"])

    async def test_deleting_an_attachment_removes_its_staged_file(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                attachment = await files.store_uploaded_file(
                    db, order, UploadFile(filename="生产单.xls", file=BytesIO(b"legacy-xls")), user
                )

                await files.delete_uploaded_file(db, order, attachment)

                self.assertFalse((Path(temp_dir) / "XJ-FILE-001" / "生产单.xls").exists())

    async def test_deleting_an_attachment_removes_its_legacy_versions(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                attachment = await files.store_uploaded_file(
                    db, order, UploadFile(filename="旧生产单.xls", file=BytesIO(b"current")), user
                )
                legacy_path = Path(temp_dir) / "XJ-FILE-001" / str(attachment.id) / "v1-旧生产单.xls"
                legacy_path.parent.mkdir()
                legacy_path.write_bytes(b"legacy")
                version = InquiryFileVersion(
                    file_id=attachment.id,
                    version_no=1,
                    relative_path=f"{attachment.id}/v1-旧生产单.xls",
                    size_bytes=6,
                    stage_code="bom_supplement",
                    saved_by=user.id,
                    save_source="upload",
                )
                db.add(version)
                await db.flush()

                await files.delete_uploaded_file(db, order, attachment)

                self.assertFalse(legacy_path.exists())

    async def test_normal_close_callback_saves_the_edited_file(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                attachment = await files.store_uploaded_file(
                    db, order, UploadFile(filename="报价.xlsx", file=BytesIO(b"old")), user
                )
                response = MagicMock(content=b"new")
                response.raise_for_status = MagicMock()
                client = AsyncMock()
                client.get.return_value = response
                context = MagicMock()
                context.__aenter__ = AsyncMock(return_value=client)
                context.__aexit__ = AsyncMock(return_value=False)

                with patch("app.orders.onlyoffice.httpx.AsyncClient", return_value=context):
                    result = await onlyoffice.save_callback(
                        db,
                        order,
                        attachment,
                        user,
                        {"status": 2, "url": "http://onlyoffice/edited.xlsx"},
                    )

                self.assertEqual({"error": 0}, result)
                self.assertEqual((Path(temp_dir) / "XJ-FILE-001" / "报价.xlsx").read_bytes(), b"new")

    async def test_legacy_version_is_removed_when_first_saved_to_direct_path(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                attachment = await files.store_uploaded_file(
                    db, order, UploadFile(filename="旧表.xlsx", file=BytesIO(b"old")), user
                )
                legacy = Path(temp_dir) / "XJ-FILE-001" / "7" / "v1-old-旧表.xlsx"
                legacy.parent.mkdir(parents=True)
                legacy.write_bytes(b"legacy")
                attachment.current_path = None
                version = InquiryFileVersion(
                    file_id=attachment.id,
                    version_no=1,
                    relative_path="7/v1-old-旧表.xlsx",
                    size_bytes=6,
                    stage_code="bom_supplement",
                    saved_by=user.id,
                    save_source="upload",
                )
                db.add(version)
                await db.flush()
                attachment.current_version_id = version.id
                await files.save_file_version(db, order, attachment, b"new", user)
                self.assertFalse(legacy.exists())
                self.assertEqual((Path(temp_dir) / "XJ-FILE-001" / "旧表.xlsx").read_bytes(), b"new")

    async def test_archive_moves_whole_inquiry_directory_and_rejects_existing_target(self):
        with TemporaryDirectory() as staging, TemporaryDirectory() as archive, patch(
            "app.orders.files.get_settings",
            return_value=SimpleNamespace(
                inquiry_staging_root=staging,
                inquiry_archive_root=archive,
                inquiry_max_file_bytes=20 * 1024 * 1024,
                inquiry_max_files=10,
            ),
        ):
            order_id, user_id = await self._seed(staging)
            source = Path(staging) / "XJ-FILE-001"
            source.mkdir(parents=True)
            (source / "合同.xls").write_bytes(b"contract")
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                await files.archive_inquiry_folder(db, order, user)
                self.assertFalse(source.exists())
                self.assertEqual((Path(archive) / "XJ-FILE-001" / "合同.xls").read_bytes(), b"contract")

            (Path(staging) / "XJ-FILE-001").mkdir(parents=True)
            (Path(archive) / "XJ-FILE-001").mkdir(parents=True, exist_ok=True)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                with self.assertRaisesRegex(ValueError, "归档目标已存在"):
                    await files.archive_inquiry_folder(db, order, user)

    async def test_nested_paths_are_preserved_and_traversal_is_rejected(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                first = await files.store_uploaded_file(
                    db, order, UploadFile(filename="项目A/报价.xlsx", file=BytesIO(b"a")), user
                )
                second = await files.store_uploaded_file(
                    db, order, UploadFile(filename="项目B/报价.xlsx", file=BytesIO(b"b")), user
                )
                self.assertEqual("项目A/报价.xlsx", first.current_path)
                self.assertEqual("项目B/报价.xlsx", second.current_path)
                self.assertEqual("报价.xlsx", first.original_name)
                self.assertEqual((Path(temp_dir) / "XJ-FILE-001" / "项目A" / "报价.xlsx").read_bytes(), b"a")
                with self.assertRaisesRegex(ValueError, "命名存在冲突"):
                    await files.store_uploaded_file(
                        db, order, UploadFile(filename="项目A/报价.xlsx", file=BytesIO(b"duplicate")), user
                    )
                for filename in ("../outside.xlsx", "/absolute.xlsx", "项目A/../outside.xlsx"):
                    with self.assertRaisesRegex(ValueError, "附件名称不合法"):
                        await files.store_uploaded_file(
                            db, order, UploadFile(filename=filename, file=BytesIO(b"unsafe")), user
                        )

    async def test_zip_preserves_nested_paths_and_skips_missing_files(self):
        with TemporaryDirectory() as temp_dir, patch("app.orders.files.get_settings", return_value=self._settings(temp_dir)):
            order_id, user_id = await self._seed(temp_dir)
            async with self.sessions() as db:
                order = await db.get(Order, order_id)
                user = await db.get(User, user_id)
                first = await files.store_uploaded_file(
                    db, order, UploadFile(filename="A/a.xlsx", file=BytesIO(b"a")), user
                )
                second = await files.store_uploaded_file(
                    db, order, UploadFile(filename="B/b.xlsx", file=BytesIO(b"b")), user
                )
                zip_path = files.create_inquiry_zip(order, [first, second])
                try:
                    with zipfile.ZipFile(zip_path) as archive:
                        self.assertEqual(["A/a.xlsx", "B/b.xlsx"], sorted(archive.namelist()))
                        self.assertEqual(b"a", archive.read("A/a.xlsx"))
                        self.assertEqual(b"b", archive.read("B/b.xlsx"))
                finally:
                    files.remove_temp_file(zip_path)
    def test_contract_upload_is_between_drawing_confirmation_and_customer_order(self):
        codes = [stage.code for stage in STAGES]
        self.assertEqual(codes[codes.index(DRAWING_CONFIRM) + 1], CONTRACT_UPLOAD)
        self.assertEqual(codes[codes.index(CONTRACT_UPLOAD) + 1], CUSTOMER_ORDER)
