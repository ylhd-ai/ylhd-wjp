# 订单详情状态标签布局实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将订单详情中的当前阶段、当前节点和状态改为立项号下方的彩色小标签，并把订单基础字段合并到同一张详情卡片。

**Architecture:** 仅调整 `OrderDetailPage.vue` 的模板和 scoped CSS，不改变订单接口、状态计算或数据结构。详情 Hero 卡片负责标题、彩色状态标签、操作按钮和统一字段区；原本重复的顶部概览、绿色待办提示和外部摘要区移除。

**Tech Stack:** Vue 3 Composition API、Naive UI、Vitest、Vite。

## Global Constraints

- 保留当前分支已有修改，不修改 ERP 自动刷新相关文件。
- 当前节点只使用 `currentStageName` 展示节点名称，不追加“人工节点”。
- 客户等级和数量继续按非必填字段展示，空值显示占位符。
- 本次不修改后端接口、数据库或权限逻辑。

---

### Task 1: 添加订单详情布局回归测试

**Files:**
- Create: `frontend/src/__tests__/order-detail-layout.spec.js`
- Test: `frontend/src/pages/OrderDetailPage.vue`

**Interfaces:**
- Consumes: 订单详情 Vue 单文件组件源码。
- Produces: 对统一详情卡片和三个彩色标签的可重复断言。

- [ ] **Step 1: Write the failing test**

断言模板包含三个标签字段、询案号统一字段区，并不再包含旧的顶部概览和绿色待办横幅。

- [ ] **Step 2: Run the focused test**

Run: `npm test -- --run src/__tests__/order-detail-layout.spec.js`

Expected: FAIL，因为正式页面仍使用旧的 `detail-meta`、`current-status-banner` 和外部 `detail-summary-grid` 结构。

### Task 2: 应用详情布局

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`

**Interfaces:**
- Consumes: `phaseName`、`currentStageName`、`statusText` 和订单基础字段。
- Produces: 单一详情卡片中的彩色标签与统一字段区。

- [ ] **Step 1: Implement the minimal template change**

将三个状态标签放在立项号下方；将询案号、客户、客户等级、数量、当前处理人、创建人、创建时间、更新时间放进 Hero 内的字段区；删除旧概览、绿色横幅和外部重复摘要。

- [ ] **Step 2: Implement the scoped styles**

为阶段、节点、状态分别添加蓝、紫、绿的轻量标签样式，并让字段区保持四列等宽、窄屏两列/一列自适应。

### Task 3: 验证并交付

**Files:**
- Modify: `frontend/src/__tests__/order-detail-layout.spec.js` only if a test assertion needs correction after the real template is reviewed.

- [ ] **Step 1: Run focused Vitest**

Run: `npm test -- --run src/__tests__/order-detail-layout.spec.js`

Expected: PASS。

- [ ] **Step 2: Run the frontend build**

Run: `npm run build`

Expected: exit code 0。

- [ ] **Step 3: Run diff validation**

Run: `git diff --check`

Expected: no whitespace errors introduced by this task。

- [ ] **Step 4: Rebuild the frontend container and verify the live detail route**

Run: `docker compose -f docker-compose.yml up -d --build frontend`

Expected: frontend container starts and the detail route renders the three labels below the project number.
