import unittest
from pathlib import Path


class UploadProxyConfigTest(unittest.TestCase):
    def test_nginx_allows_the_backend_attachment_size_limit(self):
        config = (Path(__file__).resolve().parents[2] / "frontend" / "nginx.conf").read_text(encoding="utf-8")
        self.assertIn("client_max_body_size 20m;", config)
