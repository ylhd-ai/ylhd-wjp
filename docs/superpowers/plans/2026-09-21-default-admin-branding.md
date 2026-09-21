# 默认管理员与系统名称 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将系统浏览器标题统一为“工业智能订单协同系统”，并让数据库初始化后的 `admin` 账号可以使用默认密码 `123456` 登录。

**Architecture:** 前端只调整静态页面标题，不改变登录页面交互。后端新增 Alembic 数据迁移，使用预生成 bcrypt 哈希为 `admin` 账号补齐密码；迁移仅更新密码为空的管理员，避免覆盖已设置的密码，并通过认证函数验证哈希有效性。

**Tech Stack:** Vue 3/Vite、FastAPI、Alembic、SQLAlchemy、bcrypt、Vitest、Python unittest。

## Global Constraints

- 不修改登录接口字段和认证流程。
- 默认密码只以 bcrypt 哈希形式写入迁移，不在生产代码中保存明文。
- 迁移必须可重复执行，且不能覆盖已有非空管理员密码。
- 本次任务只暂存标题、默认账号迁移及相关测试/计划文件；保留工作区既有 ERP 修改。
- 完成前执行前端测试、前端构建、后端默认账号测试、迁移/容器验证和 `git diff --check`。

---

### Task 1: 先建立失败回归测试

**Files:**
- Create: `frontend/src/__tests__/branding.spec.js`
- Create: `backend/tests/test_default_admin_credentials.py`

**Interfaces:**
- Consumes: 当前 `frontend/index.html`、`backend/app/auth/routes.py` 和新增迁移模块。
- Produces: 标题与默认管理员密码的可重复回归断言。

- [ ] **Step 1: Write the failing tests**

  - 前端测试读取 `frontend/index.html`，断言 `<title>工业智能订单协同系统</title>`。
  - 后端测试导入新增迁移模块，断言其哈希可被 `verify_password('123456', hash)` 校验，并断言迁移 SQL 只更新空密码账号。

- [ ] **Step 2: Run the focused tests**

  Run:

  ```powershell
  npm.cmd test -- --run src/__tests__/branding.spec.js
  docker compose -f docker-compose.yml exec -T backend python -m unittest tests.test_default_admin_credentials
  ```

  Expected: 前端因页面标题仍为旧名称而失败；后端因迁移模块尚不存在而失败。

### Task 2: 实现页面标题与默认管理员迁移

**Files:**
- Modify: `frontend/index.html`
- Create: `backend/app/db/migrations/versions/021_seed_default_admin_password.py`

**Interfaces:**
- Consumes: `020_add_inquiry_customer_fields` 迁移、`app.auth.routes.verify_password`。
- Produces: revision `021_seed_default_admin_password`，为 `admin` 账号补齐 bcrypt 密码哈希。

- [ ] **Step 1: Change the browser title**

  将 `frontend/index.html` 的 `<title>` 改为：

  ```html
  <title>工业智能订单协同系统</title>
  ```

- [ ] **Step 2: Add the idempotent migration**

  新迁移声明 `revision = '021_seed_default_admin_password'`、`down_revision = '020_add_inquiry_customer_fields'`，使用固定 bcrypt 哈希：

  ```python
  DEFAULT_ADMIN_PASSWORD_HASH = '$2b$12$I7pz9qpj84x.2900IvIrougrzrxskhhiyeCmFSuK7.qZnboxhHIuu'
  ```

  `upgrade()` 先保证 `admin` 账号存在，再只更新 `password_hash IS NULL OR password_hash = ''` 的 `admin` 记录；`downgrade()` 只清除仍等于该默认哈希的记录，避免覆盖用户后来设置的密码。

### Task 3: 验证功能并提交

**Files:**
- Test: `frontend/src/__tests__/branding.spec.js`
- Test: `backend/tests/test_default_admin_credentials.py`
- Verify: `frontend/index.html`, `backend/app/db/migrations/versions/021_seed_default_admin_password.py`

- [ ] **Step 1: Run focused red-green tests**

  ```powershell
  npm.cmd test -- --run src/__tests__/branding.spec.js
  docker compose -f docker-compose.yml exec -T backend python -m unittest tests.test_default_admin_credentials
  ```

- [ ] **Step 2: Run full validation**

  ```powershell
  npm.cmd test -- --run
  npm.cmd run build
  docker compose -f docker-compose.yml up -d --build backend frontend
  docker compose -f docker-compose.yml exec -T backend python -m unittest tests.test_default_admin_credentials
  Invoke-WebRequest -UseBasicParsing http://localhost:8001/api/health
  git diff --check
  ```

- [ ] **Step 3: Review and commit only this task**

  Confirm staged files exclude existing ERP modifications, then commit with:

  ```powershell
  git commit -m "设置系统名称与默认管理员密码"
  ```
