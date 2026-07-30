from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AdminUserPermissionsTest(unittest.TestCase):
    def test_admin_user_endpoints_do_not_allow_viewer(self):
        routes = (ROOT / "app" / "admin" / "routes.py").read_text(encoding="utf-8")

        user_section = routes.split("# ── Config: Transitions", 1)[0]
        self.assertNotIn("require_admin_or_viewer", user_section)
        self.assertIn("current_user: User = Depends(require_admin)", user_section)

    def test_obsolete_admin_or_viewer_dependency_removed(self):
        middleware = (ROOT / "app" / "auth" / "middleware.py").read_text(encoding="utf-8")

        self.assertNotIn("def require_admin_or_viewer", middleware)
