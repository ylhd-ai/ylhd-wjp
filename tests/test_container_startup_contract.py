from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ContainerStartupContractTest(unittest.TestCase):
    def test_command_arguments_are_executed_without_starting_uvicorn(self) -> None:
        source = (ROOT / "backend" / "entrypoint.sh").read_text(encoding="utf-8")
        forward = 'if [ "$#" -gt 0 ]; then\n  exec "$@"\nfi'
        self.assertIn(forward, source)
        self.assertLess(source.index(forward), source.index("Starting uvicorn"))

    def test_test_compose_uses_dedicated_backend_test_service(self) -> None:
        source = (ROOT / "docker-compose.test.yml").read_text(encoding="utf-8")
        self.assertIn("backend-test:", source)
        self.assertIn('ERP_ENABLED: "false"', source)
        self.assertIn('command: ["pytest", "-q"]', source)
        self.assertIn("Dockerfile.test", source)
        self.assertNotIn("container_name: damo-backend", source)

    def test_test_image_declares_pytest_dependencies(self) -> None:
        dockerfile = (ROOT / "backend" / "Dockerfile.test").read_text(encoding="utf-8")
        requirements = (ROOT / "backend" / "requirements-test.txt").read_text(encoding="utf-8")
        self.assertIn("COPY requirements.txt requirements-test.txt ./", dockerfile)
        self.assertIn("requirements-test.txt", dockerfile)
        self.assertIn("pytest", requirements)


if __name__ == "__main__":
    unittest.main()
