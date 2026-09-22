# 容器启动与测试隔离实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让生产容器和测试容器使用不同的 Docker Compose 服务与命令，避免测试命令误启动 ERP 后台调度器。

**Architecture:** 生产服务继续通过 `docker-compose.yml` 的 `backend` 启动 Uvicorn。新增 `docker-compose.test.yml` 的 `backend-test` 专门执行测试；入口脚本收到命令参数时直接执行该命令，只有无参数时才启动正式 Web 服务。启动规范文档统一记录生产、后端测试和前端测试命令。

**Tech Stack:** Docker Compose、Bash、Python unittest/pytest、Vitest、Markdown。

## Global Constraints

- 测试容器必须使用 `--rm`，不得持久运行。
- 测试服务必须显式设置 `ERP_ENABLED=false`。
- 生产服务继续使用 `docker compose -f docker-compose.yml up -d --build backend frontend`。
- 不删除或修改数据库数据卷。
- 代码修改后必须先运行测试服务，再按需重建生产服务。

---

### Task 1: 固化入口脚本的命令转发行为

**Files:**
- Modify: `backend/entrypoint.sh`
- Test: `tests/test_container_startup_contract.py`

- [ ] **Step 1: Write the failing contract test**

新增测试读取入口脚本，要求参数转发逻辑出现在 Uvicorn 启动逻辑之前。测试文件位于仓库根目录，避免在后端测试容器中读取不存在的宿主机 Compose 文件：

```python
from pathlib import Path
import unittest


class EntrypointContractTest(unittest.TestCase):
    def test_command_arguments_are_executed_without_starting_uvicorn(self) -> None:
        source = Path("backend/entrypoint.sh").read_text(encoding="utf-8")
        forward = 'if [ "$#" -gt 0 ]; then\n  exec "$@"\nfi'
        self.assertIn(forward, source)
        self.assertLess(source.index(forward), source.index("Starting uvicorn"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the contract test and confirm it fails**

Run: `\.venv\Scripts\python.exe -m pytest tests/test_container_startup_contract.py -v`

Expected: FAIL because the current entrypoint ignores command arguments.

- [ ] **Step 3: Implement the minimal entrypoint change**

在 `export PYTHONPATH=/app` 后、等待 MySQL 前加入：

```bash
if [ "$#" -gt 0 ]; then
  exec "$@"
fi
```

- [ ] **Step 4: Run the contract test and confirm it passes**

Run: `\.venv\Scripts\python.exe -m pytest backend/tests/test_entrypoint_contract.py -v`

Expected: PASS.

### Task 2: 增加独立测试 Compose 服务

**Files:**
- Create: `docker-compose.test.yml`
- Test: `tests/test_container_startup_contract.py`

- [ ] **Step 1: Write the failing Compose contract test**

在同一个仓库根目录契约测试中检查测试 Compose 不复用生产 `backend` 服务，并关闭 ERP：

```python
from pathlib import Path
import unittest


class TestComposeContractTest(unittest.TestCase):
    def test_test_compose_uses_dedicated_backend_test_service(self) -> None:
        source = Path("docker-compose.test.yml").read_text(encoding="utf-8")
        self.assertIn("backend-test:", source)
        self.assertIn("ERP_ENABLED: \"false\"", source)
        self.assertIn("command: [\"pytest\", \"-q\"]", source)
        self.assertNotIn("container_name: damo-backend", source)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the contract test and confirm it fails**

Run: `\.venv\Scripts\python.exe -m pytest tests/test_container_startup_contract.py -v`

Expected: FAIL because `docker-compose.test.yml` does not exist.

- [ ] **Step 3: Add the dedicated test Compose file**

内容：

```yaml
services:
  backend-test:
    build: ./backend
    working_dir: /app
    environment:
      DATABASE_URL: sqlite+aiosqlite://
      JWT_SECRET: test-only-secret
      DEBUG: "true"
      ERP_ENABLED: "false"
      PYTHONPATH: /app
    entrypoint: ["./entrypoint.sh"]
    command: ["pytest", "-q"]
    restart: "no"
```

- [ ] **Step 4: Run the contract test and Compose config validation**

Run: `\.venv\Scripts\python.exe -m pytest backend/tests/test_test_compose_contract.py -v`

Run: `docker compose -f docker-compose.test.yml config`

Expected: contract test passes and Compose prints a valid `backend-test` service.

### Task 3: 写入启动规范并验证两套命令

**Files:**
- Create: `docs/开发与测试启动规范.md`
- Modify: `README.md`

- [ ] **Step 1: Write the startup guide**

文档必须明确记录：

```markdown
# 开发与测试启动规范

## 生产服务

docker compose -f docker-compose.yml up -d --build backend frontend

禁止用 `docker compose run backend pytest ...` 作为测试命令。

## 后端测试

docker compose -p damo-test -f docker-compose.test.yml run --rm --build backend-test

测试服务设置 `ERP_ENABLED=false`，不会启动 ERP 调度器。

## 前端测试

Set-Location frontend
npm.cmd test -- --run
npm.cmd run build

## 每次代码修改后的固定流程

1. 使用测试 Compose 运行后端测试。
2. 在 `frontend` 目录运行前端测试和构建。
3. 执行 `git diff --check`。
4. 需要部署时才执行生产 Compose 命令。
5. 执行 `docker compose -f docker-compose.yml ps`，确认只有正式服务处于运行状态。
```

- [ ] **Step 2: Link the guide from README**

在 README 的 Docker 启动说明附近增加文档链接，并同时列出生产命令和测试命令。

- [ ] **Step 3: Run both contract tests**

Run: `\.venv\Scripts\python.exe -m pytest tests/test_container_startup_contract.py -v`

Expected: all contract tests pass.

- [ ] **Step 4: Run the dedicated backend test container**

Run: `docker compose -p damo-test -f docker-compose.test.yml run --rm --build backend-test`

Expected: tests complete and `docker ps -a --filter name=damo-backend-test` has no persistent test service.

- [ ] **Step 5: Validate the production command separately**

Run: `docker compose -f docker-compose.yml up -d --build backend frontend`

Then run: `docker compose -f docker-compose.yml ps backend frontend`

Expected: only the formal `damo-backend` and `damo-frontend` services are running.

### Task 4: Final verification and single-task commit

**Files:**
- Include only files from Tasks 1–3 in the commit.

- [ ] **Step 1: Run backend and frontend verification**

Run: `\.venv\Scripts\python.exe -m pytest backend/tests -q`

Run from `frontend`: `npm.cmd test -- --run` and `npm.cmd run build`.

- [ ] **Step 2: Check the staged diff**

Run: `git diff --check` and `git diff --cached --check`.

- [ ] **Step 3: Commit once with a Chinese summary**

Use: `git commit -m "隔离生产与测试容器启动"`
