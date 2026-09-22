# ERP 会话自动续期与重登录 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在金蝶 ERP 会话过期时由后台自动重登录并重试请求，普通用户不需要重新登录。

**Architecture:** 在 KingdeeClient 的统一 HTTP 请求层增加会话过期识别、Cookie 清理、一次性重登录和请求重放；同步服务与手动刷新继续复用该客户端。订单详情接口将会话恢复失败转换为面向用户的稳定提示。

**Tech Stack:** Python 3.12、httpx、FastAPI、SQLAlchemy、unittest、Vue 3、Vitest、Docker Compose。

## Global Constraints

- 不修改本系统 JWT 的有效期和登录流程。
- ERP 密码只从环境变量或现有配置读取，不写入代码和日志。
- 单次 ERP 业务请求最多自动重登录一次。
- 只修改本次会话恢复相关文件，不混入工作区已有 ERP 其他改动。

---

### Task 1: Add failing ERP session recovery tests

**Files:**
- Create: backend/tests/test_erp_session_recovery.py
- Modify: backend/app/erp/kingdee_client.py only after the red test is confirmed

**Interfaces:**
- The test transport returns a successful login, a session-expired query response, a second successful login, and a successful query response.
- The client must issue two login calls and two query calls, returning the final query rows.

- [ ] **Step 1: Write the failing test** for session expiration and failed re-login.
- [ ] **Step 2: Run the focused tests** and confirm they fail because the client does not re-login.
- [ ] **Step 3: Implement the minimal client recovery behavior.**
- [ ] **Step 4: Run the focused tests** and confirm both pass.

### Task 2: Hide raw ERP session errors from ordinary users

**Files:**
- Modify: backend/app/erp/routes.py
- Test: backend/tests/test_erp_session_recovery.py
- Modify: frontend/src/__tests__/frontend-fixes.spec.js only if the existing API text contract requires it

**Interfaces:**
- Add a small error-classification helper for known ERP session-expired messages.
- Map only that class of error to ERP 正在重新连接，系统将自动重试 in the order detail response.

- [ ] **Step 1: Add a failing assertion** that a session-expired sync error is converted to the user-safe message.
- [ ] **Step 2: Run the focused test** and confirm the raw message is still returned.
- [ ] **Step 3: Implement the user-safe mapping without hiding unrelated configuration errors.**
- [ ] **Step 4: Run the focused backend and frontend tests.**

### Task 3: Rebuild and verify the deployed services

**Files:**
- No additional source files.

- [ ] **Step 1: Run python -m pytest backend/tests/test_erp_session_recovery.py -q in an environment with backend dependencies.**
- [ ] **Step 2: Run npm.cmd test -- --run and npm.cmd run build in frontend.**
- [ ] **Step 3: Rebuild and restart backend and frontend with Docker Compose.**
- [ ] **Step 4: Confirm both containers are Up and http://localhost/ returns 200.**
- [ ] **Step 5: Run git diff --check, stage only this task's files, and commit with a Chinese summary.**
