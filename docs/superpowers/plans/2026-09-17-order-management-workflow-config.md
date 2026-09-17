# 订单管理与流程配置视觉改版实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** 将正式系统的订单管理和流程配置页面改成已确认截图的卡片式布局，同时保留现有业务接口、权限、编辑、历史与回滚功能。

**Architecture:** 只调整 Vue 页面模板与 scoped CSS；订单列表继续使用现有 listOrders 查询和 OrderTable 数据源，流程配置继续使用现有配置 API 与弹窗逻辑。ERP 定时同步先增加独立的视觉卡片和本地展示状态，不接入真实 ERP。

**Tech Stack:** Vue 3、Naive UI、Vue Router、Vitest、Vite、Docker Compose。

## Global Constraints

- 保留现有订单详情跳转、分页、筛选回填、流程节点编辑、版本历史、回滚和审批人配置。
- 不修改订单、流程节点、审批级别和历史记录的数据模型。
- ERP 首期不连接真实 ERP；页面明确显示当前为占位同步状态。
- 视觉统一为浅灰页面背景、白色卡片、绿色主按钮、彩色状态标签。

---

### Task 1: 为两个页面补充结构回归测试

**Files:**
- Modify: frontend/src/__tests__/frontend-fixes.spec.js
- Create: frontend/src/__tests__/management-pages.spec.js

**Interfaces:**
- Tests read the Vue SFC source and verify required visible sections and preserved behavior hooks.
- Later tasks must keep the asserted class names, labels, and existing handlers.

- [ ] **Step 1: Write failing tests**

Add assertions for OrderListPage.vue containing filter-bar, order-list-card, inquiry/project columns, lifecycle filter, and detail navigation; add assertions for WorkflowConfigPage.vue containing pmc-config-card, erp-sync-card, sync-results-card, and existing showHistory, doRevertNode, and confirmEditNode handlers.

- [ ] **Step 2: Run tests and verify they fail for the missing layout markers**

Run:

    cd E:\damo\frontend
    npm.cmd test -- --run src/__tests__/management-pages.spec.js

Expected: the new assertions fail because the current pages do not contain the screenshot-aligned card markers.

### Task 2: Redesign the order management page

**Files:**
- Modify: frontend/src/pages/OrderListPage.vue
- Modify: frontend/src/utils/constants.js only if a visible filter label is missing.

**Interfaces:**
- Continue consuming listOrders, nodeLabels, filterTypeMap, orderDetailLocation, and orderListReturnPath.
- Preserve updateListContext, openDetail, fetchData, route query parsing, and pagination events.

- [ ] **Step 1: Build the screenshot-aligned template**

Use a page heading with “订单列表” and “新建询案”, a filter toolbar with stage/node/handler/lifecycle/ERP status controls, and a white order-list-card containing OrderTable. Keep the existing active-filter close control and add a visual order-meta cell showing both “询案：” and “立项：”.

- [ ] **Step 2: Add data-safe filter options**

Keep existing query-backed filters for filter_type, node, search, page, and page_size; add display-only handler/lifecycle/ERP selects only when their API query parameters are supported, otherwise render them as disabled visual controls with an explicit placeholder state rather than sending unsupported parameters.

- [ ] **Step 3: Add the compact card/table CSS**

Use the screenshot dimensions as the guide: page max width 1180px, pale gray canvas, 12px card radius, light borders, compact row spacing, stage color tags, and responsive horizontal scrolling for narrow screens.

- [ ] **Step 4: Run the focused frontend tests**

Run:

    cd E:\damo\frontend
    npm.cmd test -- --run src/__tests__/management-pages.spec.js src/__tests__/orders.spec.js

Expected: all focused tests pass.

### Task 3: Redesign the workflow configuration page without removing existing tools

**Files:**
- Modify: frontend/src/pages/WorkflowConfigPage.vue
- Modify: frontend/src/components/NodeTransitionsEditor.vue only if its outer card needs the shared visual treatment.

**Interfaces:**
- Continue consuming getTransitions, transition mutation APIs, node-tree/version APIs, stage-assignee APIs, and the existing useMessage/useDialog actions.
- Preserve showHistory, doRevertNode, showEditNode, confirmEditNode, saveStageAssignees, and saveTransitions behavior.

- [ ] **Step 1: Add the PMC configuration card**

Create a pmc-config-card section near the top with the PMC stages “审批下推计划订单完成”, “物料齐套确认”, and “PMC 生产计划已下发”, using the existing stage assignee values and edit/save handlers. Keep the special “无需运算” note in a warning callout.

- [ ] **Step 2: Add the ERP sync card and recent results card**

Create an erp-sync-card with enabled status, last/next execution labels, a sync interval select, an execution time input, and an “立即同步” button. Create a sync-results-card below it with three static placeholder records and a “查看日志” link; do not call a real ERP endpoint.

- [ ] **Step 3: Arrange legacy configuration below the new top cards**

Keep the existing stage assignee list, transition matrix, node-tree version cards, node editor modal, approver modal, and history/revert modal. Group them under clear card headings and preserve all current event handlers and API calls.

- [ ] **Step 4: Add the screenshot-aligned scoped CSS**

Use a two-column desktop grid, stack the cards below 900px, use green status styling for sync-normal, purple styling for PMC, and keep modal/list content readable on smaller screens.

- [ ] **Step 5: Run focused tests and build**

Run:

    cd E:\damo\frontend
    npm.cmd test -- --run src/__tests__/management-pages.spec.js src/__tests__/frontend-fixes.spec.js
    npm.cmd run build

Expected: focused tests pass and Vite exits with code 0.

### Task 4: Deploy and visually verify both pages

**Files:**
- No new source files; rebuild Docker images from the modified frontend.

**Interfaces:**
- Formal pages are served by http://127.0.0.1/; the 8765 page remains the static prototype reference.

- [ ] **Step 1: Run the full frontend test suite**

    cd E:\damo\frontend
    npm.cmd test

Expected: all frontend test files pass.

- [ ] **Step 2: Rebuild only the necessary services**

    cd E:\damo
    docker compose -f docker-compose.yml up -d --build frontend backend

Do not remove database volumes.

- [ ] **Step 3: Verify container health and HTTP response**

Confirm damo-frontend and damo-backend are running, http://127.0.0.1/ returns HTTP 200, and the login session can open /orders and /workflow-config.

- [ ] **Step 4: Verify visual and interaction requirements**

Check that the order list shows both inquiry/project identifiers, the filter bar, card table, status tags, and detail navigation; check that workflow configuration shows the PMC card, ERP sync card, recent sync results, and that existing history/edit controls remain present.
