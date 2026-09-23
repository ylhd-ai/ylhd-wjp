# 时限与提醒前端预览风格重构实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将“时限与提醒”页面重构为预览页风格的管理后台布局，同时保留现有配置、导入、编辑和日志功能。

**Architecture:** `ReminderConfigPage.vue` 负责页面框架、页签、摘要卡片、节点规则与提醒日志；`WorkCalendarAdmin.vue` 保留日历相关请求与弹窗逻辑，仅重组为页签内容所需的卡片、表格和按需展开区域。现有 `frontend/src/api/config.js` 接口不变。

**Tech Stack:** Vue 3 Composition API、Naive UI、Vitest、Vite。

## Global Constraints

- 一个用户任务的代码、测试和设计文档一次性提交，提交摘要使用中文，不推送远端。
- 不修改后端 API、数据库、权限和时限计算逻辑。
- 页面流程判断使用现有稳定业务编码，API 请求继续集中在 `frontend/src/api/config.js`。
- 异步操作必须显示加载、成功和失败状态；只暂存本任务相关文件。

---

### Task 1: 为预览风格页面建立回归测试

**Files:**
- Modify: `frontend/src/__tests__/management-pages.spec.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Test: `frontend/src/__tests__/management-pages.spec.js`

**Interfaces:**
- Consumes: 当前 `ReminderConfigPage.vue` 与 `WorkCalendarAdmin.vue` 的源码结构。
- Produces: 页面页签、摘要卡片、默认折叠、日志列名和工作日历入口的回归约束。

- [ ] **Step 1: 写入失败测试**

在现有页面结构测试中增加断言：页面包含 `reminder-config-shell`、`summary-grid`、`config-tabs`、`activeTab`、`default-tab` 和“提醒触发时间”；工作日历组件包含 `calendar-admin-shell`、`calendar-summary` 和“例外日期”。

- [ ] **Step 2: 运行测试确认失败**

运行 `cd E:\damo\frontend; npm test -- src/__tests__/management-pages.spec.js src/__tests__/frontend-fixes.spec.js`，预期新增断言因现有页面没有这些布局标识而失败。

- [ ] **Step 3: 确认失败原因**

确认失败原因是缺少预览布局结构，而不是测试路径、语法或依赖错误。

### Task 2: 重构时限与提醒页面框架

**Files:**
- Modify: `frontend/src/pages/ReminderConfigPage.vue`
- Test: `frontend/src/__tests__/management-pages.spec.js`

**Interfaces:**
- Consumes: `getSlaRules`、`getReminderLogs`、`updateSlaRule` 和现有规则辅助函数。
- Produces: `activeTab`、摘要卡片、三个内容页签、阶段规则展示和“提醒触发时间”日志列。

- [ ] **Step 1: 增加页面状态与摘要计算**

保留现有加载和保存状态，增加 `activeTab = ref('node')` 与摘要计算，摘要展示默认日历、`08:00-12:00 / 13:00-18:00`、规则数量和异常提醒数量。

- [ ] **Step 2: 替换页面模板布局**

使用 `reminder-config-shell`、`summary-grid` 和 `config-tabs` 结构，包含页面标题、说明提示、摘要卡片和三个页签。节点页签保留 `phase.rules`、关键词搜索和 `openEditor`；工作日历页签嵌入 `WorkCalendarAdmin`；节假日页签提供批量调整/导入说明。

- [ ] **Step 3: 调整日志列标题和状态视觉**

将日志列中的“逾期时间”改为“提醒触发时间”，保留 `deadline_at` 作为原提醒时间，继续使用现有状态映射。

- [ ] **Step 4: 添加预览风格响应式样式**

使用蓝灰页面背景、白色圆角卡片、绿色主色、页签下划线、摘要卡片和紧凑规则行；在 `900px` 以下切换单列，`680px` 以下将工具栏和规则摘要纵向排列。

- [ ] **Step 5: 运行目标测试确认通过**

运行 Task 1 的 Vitest 命令，预期新增布局断言通过且既有断言不回归。

### Task 3: 重构工作日历管理组件的视觉层级

**Files:**
- Modify: `frontend/src/components/WorkCalendarAdmin.vue`
- Test: `frontend/src/__tests__/management-pages.spec.js`

**Interfaces:**
- Consumes: 现有工作日历、部门、例外日期 API 和编辑弹窗函数。
- Produces: 日历摘要、日历模板表格、部门绑定卡片、按需展开例外日期卡片；不改变 API 参数。

- [ ] **Step 1: 重组现有嵌套结构**

保留 `loadCalendars`、`loadExceptions`、`openCalendarEditor`、`saveCalendar`、`openExceptionEditor`、`saveException`、`applyBatch` 和 `importFile`，将模板选择、日历详情、部门归属和例外日期改为预览风格卡片和表格。

- [ ] **Step 2: 增加日历摘要与默认收起状态**

显示班制、版本、工作时段和绑定部门数量；例外日期区域默认不展开，点击入口后再展示例外日期表。

- [ ] **Step 3: 保留编辑与导入入口**

日历新增/编辑、部门新增、日期新增、批量设置和 CSV/XLSX 导入继续可用；工具栏在窄屏自动换行。

- [ ] **Step 4: 运行组件相关测试与构建**

运行 `cd E:\damo\frontend; npm test -- src/__tests__/management-pages.spec.js; npm run build`，预期测试通过并构建成功。

### Task 4: 全量验证与任务交付

**Files:**
- Modify: `docs/superpowers/specs/2026-09-23-reminder-config-preview-redesign-design.md`（仅在实现与设计有差异时更新）
- Verify: `frontend/src/pages/ReminderConfigPage.vue`
- Verify: `frontend/src/components/WorkCalendarAdmin.vue`

**Interfaces:**
- Consumes: Task 1–3 完成后的页面和测试。
- Produces: 可构建、可回归测试、无差异空白错误的前端改版。

- [ ] **Step 1: 运行完整前端测试**

运行 `cd E:\damo\frontend; npm test`，预期全部 Vitest 测试通过。

- [ ] **Step 2: 运行构建验证**

运行 `cd E:\damo\frontend; npm run build`，预期构建成功，无 Vue 模板或样式编译错误。

- [ ] **Step 3: 检查差异和工作区范围**

运行 `cd E:\damo; git diff --check; git status --short`，确认只包含本任务页面、组件、测试、计划和设计文档，不暂存已有未跟踪文件。

- [ ] **Step 4: 一次性提交**

只暂存本任务文件，使用 `git commit -m "重构时限提醒配置页面"` 提交，不推送远端，不加入 `.superpowers/brainstorm/` 或其他已有未跟踪文件。
