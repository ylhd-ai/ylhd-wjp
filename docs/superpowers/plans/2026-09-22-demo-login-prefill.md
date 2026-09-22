# 演示登录默认填充实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 仅在 Docker 演示构建中自动填充 `admin / 123456`，普通前端构建保持登录表单为空。

**Architecture:** 登录页从 `import.meta.env.VITE_DEMO_LOGIN_USER` 和 `import.meta.env.VITE_DEMO_LOGIN_PASSWORD` 读取演示值，未配置时使用空字符串。前端 Docker 构建通过 build args 注入环境变量，密码不写入 Vue 源码；用户仍可修改表单后登录。

**Tech Stack:** Vue 3 Composition API、Vite、Vitest、Docker Compose、Nginx。

## Global Constraints

- 演示账号密码只通过构建环境变量提供，不写入业务源码。
- 普通本地构建未配置变量时，账号和密码默认为空。
- 登录流程、后端认证接口和生产构建行为保持不变。
- 本任务只修改登录页、前端构建配置、相关测试和本实施计划。

---

### Task 1: 登录页演示值注入

**Files:**
- Modify: `frontend/src/pages/LoginPage.vue`
- Modify: `frontend/src/__tests__/login-page.spec.js`
- Modify: `frontend/Dockerfile`
- Modify: `docker-compose.yml`

**Interfaces:**
- Consumes: Vite 构建变量 `VITE_DEMO_LOGIN_USER`、`VITE_DEMO_LOGIN_PASSWORD`。
- Produces: 登录页初始化表单值；未配置变量时保持空值。

- [x] **Step 1: Write the failing test**

  Add source-level assertions that the login page reads both Vite variables and initializes the reactive form from them.

- [x] **Step 2: Run the focused test to verify it fails**

  Run `npm.cmd test -- --run src/__tests__/login-page.spec.js` in `E:\damo\frontend`.
  Expected: FAIL because the page currently initializes both fields with empty literals and has no demo variable references.

- [x] **Step 3: Implement the minimal environment-driven initialization**

  Use `import.meta.env.VITE_DEMO_LOGIN_USER || ''` and `import.meta.env.VITE_DEMO_LOGIN_PASSWORD || ''` in `LoginPage.vue`. Add Docker build args and Compose defaults that pass `admin` and `123456` only into the demo image build.

- [x] **Step 4: Run focused and full frontend verification**

  Run `npm.cmd test -- --run` and `npm.cmd run build` in `E:\damo\frontend`; both must exit with code 0.

- [x] **Step 5: Rebuild the frontend container and verify delivery**

  Run `docker compose -f docker-compose.yml build frontend` and `docker compose -f docker-compose.yml up -d frontend`. Confirm `http://localhost` returns HTTP 200.

- [ ] **Step 6: Commit the complete task once**

  Run `git diff --check`, stage only the four task files, and commit with the Chinese summary `增加演示登录默认填充`.
