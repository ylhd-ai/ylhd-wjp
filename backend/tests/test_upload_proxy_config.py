import unittest
from pathlib import Path


class UploadProxyConfigTest(unittest.TestCase):
    def test_nginx_allows_the_backend_attachment_size_limit(self):
        nginx_conf = Path(__file__).resolve().parents[2] / "frontend" / "nginx.conf"
        if not nginx_conf.exists():
            # The backend image ships only /app; nginx.conf lives in the
            # frontend build context and is verified in repo checkout runs.
            self.skipTest("frontend/nginx.conf is not available in this environment")
        config = nginx_conf.read_text(encoding="utf-8")
        self.assertIn("client_max_body_size 20m;", config)
