# 流程配置与异常提醒界面重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 统一提醒配置来源，按阶段展示时限规则，并将提醒日志重构为中文逾期异常日志。

**Architecture:** 保留现有管理 API 路径和提醒扫描流程，在模型中补充流程规则修改人、提醒截止时间和处理人快照；管理接口负责组装阶段、节点、用户名称，Vue 页面负责折叠布局和中文呈现。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Alembic、Vue 3 Composition API、Naive UI、Vitest。

## Global Constraints

- 流程配置不再暴露或写入提醒对象，时限规则是唯一提醒对象来源。
- 提醒日志只返回 `overdue` 记录；逾期时间展示节点应完成的截止时间，原提醒时间展示日志原始触发时间。
- 日志列顺序固定为：询案号、立项号、阶段、节点、处理人、触发类型、逾期时间、原提醒时间、提醒状态。
- 所有用户可见状态和列名使用中文；内部稳定编码保持英文不变。
- 数据库结构变化必须新增 Alembic migration；不删除历史流程配置中的遗留提醒对象列。
- 只暂存本任务涉及的设计文档、计划、代码、测试和迁移文件。

## Files

- Create: `backend/app/db/migrations/versions/024_add_reminder_log_context.py` — 新增流程规则修改人和提醒日志上下文字段。
- Modify: `backend/app/workflow/config_models.py` — 增加模型字段。
- Modify: `backend/app/workflow/config_service.py` — 移除提醒对象的运行时输入输出，并支持记录修改人。
- Modify: `backend/app/admin/schemas.py` — 调整流程配置和日志响应字段。
- Modify: `backend/app/admin/routes.py` — 保存修改人、组装阶段/节点/处理人、只查询逾期日志。
- Modify: `backend/app/workflow/reminder_service.py` — 写入截止时间和处理人快照。
- Modify: `frontend/src/pages/WorkflowConfigPage.vue` — 删除提醒对象，重排状态、保存按钮和修改信息。
- Modify: `frontend/src/pages/ReminderConfigPage.vue` — 按阶段折叠展示时限规则，重排日志列并中文化状态。
- Modify: `frontend/src/__tests__/management-pages.spec.js` — 更新流程配置页面结构断言并增加时限/日志断言。
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js` — 增加中文日志字段和阶段布局回归断言。
- Modify: `backend/tests/test_workflow_admin_api.py` — 覆盖修改人、逾期过滤和日志业务字段。
- Modify: `backend/tests/test_reminder_service.py` — 覆盖提醒日志截止时间和处理人快照。
- Create: `docs/superpowers/specs/2026-09-22-reminder-config-layout-design.md` — 已确认的设计文档。

## Task 1: Extend persistence and API contracts

**Files:** migration, workflow models/service, admin schemas/routes.

- [x] **Step 1: Write failing backend tests** for `updated_by`, `deadline_at`, handler snapshots, and `reminder_type == overdue` filtering.
- [x] **Step 2: Run the focused tests and confirm failure** with missing response fields/columns.
- [x] **Step 3: Add the migration and model fields** while keeping the legacy workflow reminder column for compatibility.
- [x] **Step 4: Remove `reminder_recipients` from request/response conversion** and set workflow `updated_by` during saves.
- [x] **Step 5: Extend reminder log response assembly** with `project_no`, phase name, node name, handler names, deadline and original trigger time; map Outbox statuses to Chinese display values at the frontend boundary.
- [x] **Step 6: Run the focused backend tests** and confirm they pass.

## Task 2: Persist reminder context during scans

**Files:** `backend/app/workflow/reminder_service.py`, `backend/tests/test_reminder_service.py`.

- [x] **Step 1: Add a failing assertion** that a created overdue log contains the SLA deadline and the node assignee user ID snapshot.
- [x] **Step 2: Run the focused reminder test and confirm it fails** because the fields are not populated.
- [x] **Step 3: Resolve current stage assignees once per order** and write `deadline_at` plus `assignee_user_ids_json` with each log.
- [x] **Step 4: Run `python -m unittest backend/tests/test_reminder_service.py -v`** and confirm all reminder tests pass.

## Task 3: Redesign workflow configuration page

**Files:** `frontend/src/pages/WorkflowConfigPage.vue`, `frontend/src/__tests__/management-pages.spec.js`.

- [x] **Step 1: Add failing source assertions** for absence of reminder-object controls, header save placement, and modifier metadata.
- [x] **Step 2: Run the focused Vitest file and confirm the new assertions fail.**
- [x] **Step 3: Remove the reminder-object section and request field; move save next to the enabled status tag; render modifier/time below it.**
- [x] **Step 4: Run the focused Vitest file and confirm it passes.**

## Task 4: Redesign SLA and reminder log page

**Files:** `frontend/src/pages/ReminderConfigPage.vue`, `frontend/src/__tests__/frontend-fixes.spec.js`, `frontend/src/__tests__/management-pages.spec.js`.

- [x] **Step 1: Add failing source assertions** for phase collapse, the exact nine log columns, no “创建时间”/Outbox English text, and Chinese status mapping.
- [x] **Step 2: Run the focused Vitest files and confirm the new assertions fail.**
- [x] **Step 3: Group SLA rules by `parent_node_id`, render six collapsible phase cards, and show modifier/time on each rule row.**
- [x] **Step 4: Replace the log table columns with the confirmed order and render empty values as “未填写/未配置”.**
- [x] **Step 5: Run the focused Vitest files and confirm they pass.**

## Task 5: Full verification and handoff

- [x] **Step 1: Run backend focused tests for admin workflow and reminder service.**
- [x] **Step 2: Run the full frontend Vitest suite.**
- [x] **Step 3: Run the frontend production build.**
- [x] **Step 4: Run `git diff --check` and inspect `git status`/diff for unrelated files.**
- [x] **Step 5: Commit all task files once with a concise Chinese summary.**
