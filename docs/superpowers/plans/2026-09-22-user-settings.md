# 用户设置窗口 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在右上角用户名入口中加入个人资料、修改密码和退出登录功能。

**Architecture:** 复用现有 Layout 顶部用户区域和 Pinia 用户状态；新增认证服务函数及 `PUT /api/auth/password` 接口处理密码校验和 bcrypt 哈希更新；前端用 Naive UI 下拉菜单和两个弹窗完成交互。姓名、企业微信账号、角色和权限只读，不新增数据库字段。

**Tech Stack:** FastAPI、Pydantic v2、SQLAlchemy AsyncSession、bcrypt、Vue 3 Composition API、Pinia、Naive UI、Vitest。

## Global Constraints

- 个人资料只读，不能修改姓名、企业微信账号、角色或权限。
- 修改密码必须验证旧密码；新密码至少 6 位且不能与旧密码相同。
- 修改密码成功后清除当前登录令牌并回到登录页。
- 不实现通知/提醒个人偏好和企业微信 OAuth/扫码登录。
- 不新增数据库字段或迁移；复用现有 `users.password_hash`。
- 只暂存当前任务文件，不混入已有 ERP 改动；提交前运行相关测试、构建和 `git diff --check`。

---

### Task 1: 后端密码服务与认证接口测试

**Files:**
- Create: `backend/app/auth/service.py`
- Modify: `backend/app/auth/routes.py`
- Create: `backend/tests/test_auth_password.py`

**Interfaces:**
- `service.change_password(user: User, current_password: str, new_password: str) -> None`。
- `PUT /api/auth/password` 接受 `current_password` 和 `new_password`，返回 `PasswordChangeResponse`。

- [ ] **Step 1: Write the failing backend tests**

Create an in-memory SQLite async test fixture with a bcrypt-hashed user and test that the service accepts the correct old password, rejects a wrong old password, rejects a new password shorter than 6 characters, rejects an unchanged password, and leaves `role`, `display_name`, and `wecom_userid` unchanged.

- [ ] **Step 2: Run the focused backend test**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth_password.py -v`

Expected: FAIL because `app.auth.service` and `change_password` do not exist.

- [ ] **Step 3: Implement the authentication service**

Move the reusable bcrypt `verify_password` and `hash_password` helpers into `backend/app/auth/service.py`, preserving imports from `app.auth.routes` for existing callers. Implement `change_password` to raise `ValueError` for a wrong current password, a new password shorter than 6 characters, or a new password equal to the current password; otherwise assign only `user.password_hash` to the new bcrypt hash.

- [ ] **Step 4: Add the route contract and endpoint**

Define `PasswordChangeRequest` with `new_password: str = Field(min_length=6, max_length=128)` and `PasswordChangeResponse(detail: str)`. Add `PUT /api/auth/password` with `get_current_user`, map wrong current password and same-password errors to 400, let Pydantic map length failures to 422, flush through the request session, and return `密码修改成功`.

- [ ] **Step 5: Run the focused backend test again**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth_password.py -v`

Expected: PASS.

### Task 2: Frontend user settings interaction

**Files:**
- Modify: `frontend/src/api/auth.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/stores/user.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Create: `frontend/src/__tests__/user-settings.spec.js`

**Interfaces:**
- `changePassword(currentPassword, newPassword)` calls `PUT /auth/password`.
- Layout exposes a clickable user-name button, profile modal, password modal, and logout menu item.

- [ ] **Step 1: Write the failing frontend source tests**

Assert that Layout contains a user-name button, menu entries for `个人资料`, `修改密码`, and `退出登录`, read-only profile labels, password fields for old/new/confirmation values, and a `changePassword` call; assert that the password form requires matching values and that the existing `doLogout` flow is used after success.

- [ ] **Step 2: Run the focused frontend test**

Run: `npm.cmd test -- --run src/__tests__/user-settings.spec.js` from `frontend`.

Expected: FAIL because Layout currently has only a plain user context and logout button.

- [ ] **Step 3: Implement the auth API wrapper and Layout UI**

Add `changePassword` to `frontend/src/api/auth.js`. In Layout, replace the plain user context with a button that opens a dropdown. Use the Pinia user state for profile fields, use role labels already defined in Layout, and add two Naive UI modals. The password modal validates new password length, equality, and confirmation before calling the API; on success call `doLogout()` and route to `/login`. Keep API errors visible through `useMessage` and leave the modal open on failure.

- [ ] **Step 4: Run the focused frontend test again**

Run: `npm.cmd test -- --run src/__tests__/user-settings.spec.js` from `frontend`.

Expected: PASS.

### Task 3: Regression verification and delivery

**Files:**
- Review only files changed in Tasks 1–2 and the approved design/plan documents.

- [ ] **Step 1: Run backend authentication and related tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth_password.py backend/tests/test_default_admin_credentials.py backend/tests/test_role_boundaries.py -v`.

- [ ] **Step 2: Run the full frontend suite and build**

Run `npm.cmd test` and `npm.cmd run build` from `frontend`.

- [ ] **Step 3: Check the task diff**

Run `git diff --check`; confirm there is no password value in responses, no migration, no notification preference field, and no changes to existing ERP files.

- [ ] **Step 4: Commit once with the complete task**

Stage only the user settings design, plan, backend auth files/tests, frontend auth/Layout/store files/tests, then commit with `git commit -m "新增用户设置与修改密码"`.
