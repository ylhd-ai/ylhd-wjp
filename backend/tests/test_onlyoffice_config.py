import os
import re
import unittest
from unittest.mock import patch
from types import SimpleNamespace

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["DEBUG"] = "false"

from app.auth.models import User
from app.orders.models import InquiryFile, Order
from app.orders.onlyoffice import build_editor_config, should_save_callback


class OnlyOfficeConfigTest(unittest.TestCase):
    def test_document_key_is_safe_for_onlyoffice_and_does_not_use_filename(self):
        order = Order(id=43, inquiry_no="XJ-20260812-1")
        attachment = InquiryFile(
            id=6,
            order_id=43,
            original_name="业务-xx整机-询案号-询案表 A1.xlsx",
            current_path="业务-xx整机-询案号-询案表 A1.xlsx",
        )
        user = User(id=2, display_name="业助")
        config = build_editor_config(order, attachment, None, user)["config"]
        key = config["document"]["key"]
        self.assertRegex(key, r"^[A-Za-z0-9._-]{1,128}$")
        self.assertNotIn(attachment.original_name, key)
        self.assertEqual(config["document"]["fileType"], "xlsx")

    def test_xls_document_type_is_supported(self):
        order = Order(id=43, inquiry_no="XJ-20260812-1")
        attachment = InquiryFile(id=7, order_id=43, original_name="合同.xls", current_path="合同.xls")
        user = User(id=2, display_name="业助")
        config = build_editor_config(order, attachment, None, user)["config"]
        self.assertEqual(config["document"]["fileType"], "xls")

    def test_onlyoffice_uses_backend_internal_urls_for_document_and_callback(self):
        order = Order(id=43, inquiry_no="XJ-20260812-1")
        attachment = InquiryFile(id=7, order_id=43, original_name="合同.xls", current_path="合同.xls")
        user = User(id=2, display_name="业助")
        settings = SimpleNamespace(
            app_base_url="http://10.0.0.176",
            app_internal_url="http://backend:8001",
            onlyoffice_url="http://10.0.0.176/onlyoffice",
            onlyoffice_jwt_secret="test-secret",
        )
        with patch("app.orders.onlyoffice.get_settings", return_value=settings):
            config = build_editor_config(order, attachment, None, user)["config"]
        self.assertTrue(config["document"]["url"].startswith("http://backend:8001/"))
        self.assertTrue(config["editorConfig"]["callbackUrl"].startswith("http://backend:8001/"))

    def test_editor_enables_autosave_and_force_save_callbacks(self):
        order = Order(id=43, inquiry_no="XJ-20260812-1")
        attachment = InquiryFile(id=7, order_id=43, original_name="合同.xlsx", current_path="合同.xlsx")
        user = User(id=2, display_name="业助")
        config = build_editor_config(order, attachment, None, user)["config"]
        customization = config["editorConfig"]["customization"]
        self.assertTrue(customization["autosave"])
        self.assertTrue(customization["forcesave"])

    def test_normal_close_callback_is_saved_without_manual_save(self):
        self.assertTrue(should_save_callback({"status": 2, "url": "http://onlyoffice/edited.xlsx"}))
        self.assertTrue(should_save_callback({"status": 6, "forcesavetype": 1, "url": "http://onlyoffice/edited.xlsx"}))
        self.assertTrue(should_save_callback({"status": 6, "forcesavetype": 2, "url": "http://onlyoffice/edited.xlsx"}))
        self.assertFalse(should_save_callback({"status": 4}))
