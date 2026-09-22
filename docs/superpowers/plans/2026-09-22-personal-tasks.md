# 个人代办 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在现有工业智能订单协同系统中增加“系统任务 + 个人手工事项”的个人代办页面，并在工作台提供待办摘要入口。

**Architecture:** 后端新增按用户隔离的 `personal_tasks` 表和 `/api/tasks` 聚合接口；系统任务直接复用订单工作流当前待处理节点，手工事项提供增删改查与完成操作。前端新增独立 `/my-tasks` 页面、左侧导航入口和工作台摘要卡片，系统任务只允许进入订单，手工事项允许编辑、完成和删除。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Alembic、Pydantic v2、Vue 3 Composition API、Naive UI、Vitest。

## Global Constraints

- 系统任务来自订单当前节点，不能被个人代办页面删除或伪造完成。
- 手工事项只能由所属用户读取和修改，后端必须执行归属校验。
- 个人代办页面必须展示加载、空数据和错误状态；按钮状态要反映异步操作。
- 数据库结构变化必须新增可重复执行、兼容 SQLite/MySQL 的 Alembic migration。
- 本任务只提交个人代办相关文件，不覆盖工作区内其他任务的已有修改；整个用户任务只创建一个最终提交。

---

### Task 1: 后端个人事项模型与聚合 API

**Files:**
- Create: `backend/app/personal_tasks/__init__.py`
- Create: `backend/app/personal_tasks/models.py`
- Create: `backend/app/personal_tasks/schemas.py`
- Create: `backend/app/personal_tasks/service.py`
- Create: `backend/app/personal_tasks/routes.py`
- Create: `backend/app/db/migrations/versions/025_add_personal_tasks.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/db/migrations/env.py`
- Test: `backend/tests/test_personal_tasks.py`

**Interfaces:**
- `GET /api/tasks` 返回 `{items, summary}`；每项包含 `task_type`（`system` 或 `manual`）、`status`、`title`、`note`、`due_at`、`priority`、`order_id`、`inquiry_no`、`customer_name`、`stage_name`、`can_edit`、`can_delete`、`can_complete`。
- `POST /api/tasks/manual` 创建当前用户手工事项，必填 `title`，可选 `note`、`due_at`、`priority`。
- `PATCH /api/tasks/manual/{task_id}` 更新当前用户手工事项。
- `POST /api/tasks/manual/{task_id}/complete` 将当前用户手工事项标记完成。
- `DELETE /api/tasks/manual/{task_id}` 删除当前用户手工事项。

- [ ] **Step 1: 写后端失败测试**：覆盖聚合返回系统任务和手工事项、手工事项 CRUD、完成后汇总数量变化、跨用户访问返回 404/禁止读取。
- [ ] **Step 2: 运行 `python -m unittest backend/tests/test_personal_tasks.py -v`，确认因模块/接口不存在而失败。**
- [ ] **Step 3: 增加 `PersonalTask` 模型、Pydantic schema、服务层、路由和 migration；系统任务映射复用 `orders.service.get_my_tasks`，手工任务按 `owner_id` 过滤。**
- [ ] **Step 4: 在 `main.py` 注册路由，在 Alembic env 导入模型，运行专项测试确认通过。**

### Task 2: 前端个人代办页面与 API

**Files:**
- Create: `frontend/src/api/tasks.js`
- Create: `frontend/src/pages/PersonalTasksPage.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/Layout.vue`
- Test: `frontend/src/__tests__/personal-tasks.spec.js`

**Interfaces:**
- API 层提供 `getPersonalTasks`、`createManualTask`、`updateManualTask`、`completeManualTask`、`deleteManualTask`。
- 页面使用 `/my-tasks` 路由，顶部显示全部、待处理、今日到期、已完成统计；列表区分“系统任务”和“个人事项”。
- 系统任务按钮为“进入订单”；手工事项按钮为“编辑、完成、删除”；新建和编辑共用表单弹窗。

- [ ] **Step 1: 写前端失败测试**：检查 API 方法路径、路由、导航文案、系统任务不可删除/完成、手工事项操作和加载错误状态。
- [ ] **Step 2: 运行 `npm.cmd test -- --run src/__tests__/personal-tasks.spec.js`，确认测试因页面/API不存在而失败。**
- [ ] **Step 3: 实现 API 模块、页面和导航入口；页面通过 Naive UI 提供表单校验、加载态、错误提示和确认删除。**
- [ ] **Step 4: 运行专项 Vitest，确认通过并修复模板编译问题。**

### Task 3: 工作台摘要入口、集成验证与交付

**Files:**
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/__tests__/dashboard-overview.spec.js`
- Create: `.superpowers/sdd/progress.md`（仅作为执行过程记录，不纳入提交）

- [ ] **Step 1: 为工作台“我的待办”卡片写失败测试，要求点击跳转 `/my-tasks`，并展示待处理数量。**
- [ ] **Step 2: 运行 dashboard 专项测试确认失败。**
- [ ] **Step 3: 接入 `/api/tasks` 汇总数据，新增“我的待办”卡片并保留现有订单指标。**
- [ ] **Step 4: 运行前端全量 Vitest、`npm.cmd run build`、后端全量 unittest、Alembic/容器启动验证和 `git diff --check`。**
- [ ] **Step 5: 仅暂存本任务文件，创建唯一中文提交 `新增个人代办与手工事项`，不推送远端。**
