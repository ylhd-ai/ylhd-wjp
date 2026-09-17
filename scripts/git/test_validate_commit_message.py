import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = ROOT / "scripts" / "git" / "validate_commit_message.py"


class CommitMessagePolicyTest(unittest.TestCase):
    def run_validator(self, message: str) -> subprocess.CompletedProcess[str]:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as message_file:
            message_file.write(message)
            message_path = message_file.name
        try:
            return subprocess.run(
                [sys.executable, str(VALIDATOR), message_path],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            Path(message_path).unlink(missing_ok=True)

    def test_accepts_subject_with_chinese_summary(self):
        result = self.run_validator("新增订单流转配置\n")

        self.assertEqual(0, result.returncode, result.stderr)

    def test_rejects_subject_without_chinese_summary(self):
        result = self.run_validator("feat: refresh workflow config\n")

        self.assertNotEqual(0, result.returncode)
        self.assertIn("中文", result.stderr)


if __name__ == "__main__":
    unittest.main()
