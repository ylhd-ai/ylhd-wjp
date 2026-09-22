import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")
os.environ.setdefault("DEBUG", "false")

from app.config import Settings
from app.orders.files import is_excel_lock_file


class InquiryUploadPolicyTest(unittest.TestCase):
    def test_default_inquiry_attachment_limit_is_100(self):
        self.assertEqual(Settings(_env_file=None).inquiry_max_files, 100)

    def test_excel_lock_files_require_closing_workbook(self):
        self.assertTrue(is_excel_lock_file("资料/~$报价表.xlsx"))
        self.assertTrue(is_excel_lock_file("资料/~$生产单.xls"))
        self.assertFalse(is_excel_lock_file("资料/报价表.xlsx"))
        self.assertFalse(is_excel_lock_file("资料/~$说明.txt"))
