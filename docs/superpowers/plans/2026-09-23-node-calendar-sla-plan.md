# 节点工作日历时限配置实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 移除无部门数据时的部门日历维护入口，改为按流程节点选择工作日历并计算节点时限。

**Architecture:** 保留现有工作日历模板和 `StageSlaRule.calendar_id` 数据结构，以流程节点作为配置边界。节点选择具体工作日历时使用该日历，未选择时使用系统默认日历；自然时间模式不绑定工作日历。

**Tech Stack:** Vue 3、Naive UI、FastAPI、异步 SQLAlchemy、Vitest、Docker Compose。

## Global Constraints

- 一个用户任务完成前不创建阶段性提交，代码、测试、迁移和文档一次性提交。
- 不删除已有部门数据库字段和迁移，保持已有数据兼容；本任务不再将部门作为时限计算条件。
- 前端行为修改必须有 Vitest 测试；提交前执行前端测试、构建和 `git diff --check`。
- 提交摘要使用简明中文，默认不推送远端。

---

### Task 1: 节点规则支持工作日历选择

**Files:**
- Modify: `frontend/src/pages/ReminderConfigPage.vue`
- Test: `frontend/src/__tests__/node-calendar-sla.spec.js`

**Interfaces:**
- Consumes: `getSlaRules()`, `updateSlaRule()`, `getWorkCalendars()`。
- Produces: 节点规则编辑器提交 `calendar_id: number | null`；自然时间模式提交 `calendar_id: null`。

- [x] **Step 1: Write the failing test**

断言节点时限页面加载工作日历、编辑器显示“适用工作日历”，并在保存请求中携带 `calendar_id`，不再显示部门选择字段。

- [x] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- src/__tests__/node-calendar-sla.spec.js`

Expected: FAIL because the page does not load calendars or render the node calendar selector.

- [x] **Step 3: Write minimal implementation**

在 `ReminderConfigPage.vue` 中加载日历列表，将节点规则标准化为 `calendar_id`，增加节点编辑器的工作日历下拉框，并在 `saveRule()` 中提交：

```js
calendar_id: editingRule.value.calendar_mode === 'working_day'
  ? editingRule.value.calendar_id
  : null
```

节点摘要中显示“系统默认日历”或实际日历名称。

- [x] **Step 4: Run test to verify it passes**

Run: `npm.cmd test -- src/__tests__/node-calendar-sla.spec.js`

Expected: PASS。

### Task 2: 工作日历页面移除部门维护

**Files:**
- Modify: `frontend/src/components/WorkCalendarAdmin.vue`
- Test: `frontend/src/__tests__/work-calendar-department-form.spec.js`

**Interfaces:**
- Consumes: 现有工作日历和例外日期 API。
- Produces: 工作日历页面只维护日历模板和例外日期，不请求部门接口、不显示部门区域。

- [x] **Step 1: Write the failing test**

增加断言，组件不包含部门表格、部门表单、部门接口调用，并保留工作日历和例外日期维护入口。

- [x] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- src/__tests__/work-calendar-department-form.spec.js`

Expected: FAIL because当前组件仍包含部门归属区域和部门 API。

- [x] **Step 3: Write minimal implementation**

删除部门状态、部门表格、部门编辑弹窗和部门 API 导入；将日历摘要中的“绑定部门”改为“节点规则”，显示使用系统默认日历的节点配置说明。

- [x] **Step 4: Run test to verify it passes**

Run: `npm.cmd test -- src/__tests__/work-calendar-department-form.spec.js`

Expected: PASS。

### Task 3: 全量验证与部署

**Files:**
- Modify: `docs/superpowers/plans/2026-09-23-node-calendar-sla-plan.md`

- [x] **Step 1: Run frontend tests**

Run: `npm.cmd test` in `E:\damo\frontend`。

Expected: all test files and tests pass。

- [x] **Step 2: Run frontend build**

Run: `npm.cmd run build` in `E:\damo\frontend`。

Expected: Vite build exits with code 0。

- [x] **Step 3: Check diff and rebuild Docker**

Run: `git diff --check` and `docker compose up -d --build frontend` in `E:\damo`。

Expected: no whitespace errors, frontend container starts, and `http://localhost/` returns HTTP 200。

- [x] **Step 4: Commit the complete task**

Run:

```bash
git add frontend/src/pages/ReminderConfigPage.vue frontend/src/components/WorkCalendarAdmin.vue frontend/src/__tests__/node-calendar-sla.spec.js frontend/src/__tests__/work-calendar-department-form.spec.js docs/superpowers/plans/2026-09-23-node-calendar-sla-plan.md
git commit -m "改为按流程节点配置工作日历"
```
