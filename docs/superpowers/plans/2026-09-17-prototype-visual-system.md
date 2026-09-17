# Prototype Visual System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Apply the approved dark-sidebar, card-based HTML prototype visual system to the production dashboard, order list, order detail, and administration pages.

**Architecture:** Keep all existing API calls and business logic. Add a small shared visual foundation through layout CSS and focused page-level classes, then update each page to use the common header, filters, cards, tags and table styling. The production site remains on port 80; the port-8765 file stays an independent design reference.

**Tech Stack:** Vue 3, Naive UI, Vite, Vitest, Docker Compose.

## Global Constraints

- Preserve attachment upload, download and OnlyOffice online editing.
- Do not show ERP order numbers or legacy approval actions in the new flow UI.
- Do not connect to real ERP.
- Use the prototype's dark navy sidebar, white header, light-gray canvas, rounded white cards and semantic status colors.

---

### Task 1: Shared application shell

**Files:**
- Modify: `frontend/src/components/Layout.vue`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] Write a failing test that asserts the layout source contains the dark shell classes and excludes approval navigation.
- [ ] Run `npm.cmd test -- --run src/__tests__/approval-workflow.spec.js` and verify failure.
- [ ] Implement `app-shell`, `app-sider-dark`, `app-header-light`, active navigation styling and the new product title “订单协同中心”.
- [ ] Run the focused test and verify pass.

### Task 2: Order list prototype layout

**Files:**
- Modify: `frontend/src/pages/OrderListPage.vue`
- Test: `frontend/src/__tests__/continuous-flow.spec.js`

- [ ] Write a failing source-level test for a page header, filter bar, card table and project/inquiry identifier cell.
- [ ] Run the focused test and verify failure.
- [ ] Implement the prototype title area, filter toolbar, green “新建询案” action and card table styles without changing list queries.
- [ ] Run the focused test and verify pass.

### Task 3: Dashboard prototype layout

**Files:**
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/components/StatsCards.vue`
- Test: `frontend/src/__tests__/frontend-fixes.spec.js`

- [ ] Write a failing test for dashboard metric cards and card-panel classes.
- [ ] Run the focused test and verify failure.
- [ ] Implement a prototype-style page header, metric grid, card panels and compact tables while retaining existing chart/data loading code.
- [ ] Run the focused test and verify pass.

### Task 4: Management page prototype layout

**Files:**
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Modify: `frontend/src/pages/UserManagementPage.vue`
- Test: `frontend/src/__tests__/user-management.spec.js`

- [ ] Write a failing test for card-based management heading and the absence of user-facing “多级审批” copy.
- [ ] Run the focused test and verify failure.
- [ ] Restyle user and workflow configuration cards; replace user-facing approval wording with “业务处理人/流程规则” without changing API calls.
- [ ] Run the focused test and verify pass.

### Task 5: Full visual regression verification and deployment

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue` only if visual consistency changes are needed.

- [ ] Run `npm.cmd test -- --run` from `frontend`.
- [ ] Run `npm.cmd run build` from `frontend`.
- [ ] Rebuild with `docker compose up -d --build frontend`.
- [ ] Verify `docker compose ps` reports frontend and backend as running.
