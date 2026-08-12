import os
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.datastructures import UploadFile

from app.auth.models import User
from app.db.session import Base
from app.orders import files
from app.orders.models import InquiryFileVersion, Order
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

    def test_contract_upload_is_between_drawing_confirmation_and_customer_order(self):
        codes = [stage.code for stage in STAGES]
        self.assertEqual(codes[codes.index(DRAWING_CONFIRM) + 1], CONTRACT_UPLOAD)
        self.assertEqual(codes[codes.index(CONTRACT_UPLOAD) + 1], CUSTOMER_ORDER)
