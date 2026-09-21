# ERP 节点自动刷新 Implementation Plan

> **For agentic workers:** Execute this plan task-by-task in the current `pgr` worktree. This task must produce one final Chinese commit after all tests and Docker verification pass.

**Goal:** 让 ERP 节点进入后由后台自动刷新并让订单详情页自动显示结果，不再要求用户点击刷新按钮。

**Architecture:** 复用现有 ERP 后台调度器。节点进入时重置绑定的同步时间和锁，使下一次扫描成为该节点的首次刷新；前端仅轮询本地订单状态、历史和 ERP 快照，不直接触发金蝶请求。异常时只给管理员保留手动重试入口。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Vue 3 Composition API、Vitest、Docker Compose。

## Global Constraints

- 触发式 ERP 查询仍为只读，不写回金蝶单据。
- 计划订单下推和最终齐料确认仍为人工节点。
- ERP、人工填写和系统计算字段继续分离，ERP 数据不得无条件覆盖人工数据。
- 只修改当前任务相关代码、测试和设计文档，不混入其他工作区修改。
- 一个用户任务只创建一个最终中文提交，不分段提交，不推送远端。

---

### Task 1: 后端节点进入同步状态回归测试

**Files:**
- Modify: `backend/tests/test_erp_order_service.py`

**Interfaces:**
- Consumes: `erp.service.refresh_triggered_status()` and `FakeGateway`.
- Produces: Regression coverage proving the next ERP stage starts a new automatic refresh window.

- [ ] **Step 1: Write the failing test**

Add a test that seeds a bound order, sets an old status sync timestamp, advances it through an ERP refresh, and asserts the next stage has a new entry time and cleared status sync timestamp.

- [ ] **Step 2: Run the focused test**

Run: `python -m unittest backend.tests.test_erp_order_service.ErpOrderServiceTest.test_erp_transition_resets_next_stage_sync_window -v`

Expected: FAIL because `advance_from_erp()` currently does not update `current_stage_entered_at` or clear the next-stage status timestamp.

---

### Task 2: Implement backend automatic node refresh state

**Files:**
- Modify: `backend/app/erp/service.py`
- Modify: `backend/app/orders/service.py`

**Interfaces:**
- Consumes: Existing `ErpOrderBinding`, stage codes and background scheduler.
- Produces: A new node-entry timestamp and an empty refresh window whenever an ERP node is entered.

- [ ] **Step 1: Update ERP-driven transitions**

In `advance_from_erp()`, set `current_stage_entered_at` using the existing UTC-naive convention. When entering `ERP_ORDER_REVIEWED` or `PMC_CALCULATION_COMPLETE`, clear `last_status_sync_at`. When entering `SUPPLY_ORDERS_RELEASED`, clear `last_material_sync_at`, `next_sync_at`, and `sync_lock_until`.

- [ ] **Step 2: Update manual transition into the material detail node**

In `complete_inquiry_stage()`, when the selected next stage is `SUPPLY_ORDERS_RELEASED`, clear the same material synchronization fields so the scheduler performs the first material query automatically.

- [ ] **Step 3: Run focused backend tests**

Run: `python -m unittest backend.tests.test_erp_order_service backend.tests.test_erp_material_sync -v`

Expected: all ERP service and material synchronization tests pass.

---

### Task 3: Add frontend automatic status display

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- Consumes: `getOrder()`, `getOrderHistory()`, and `getErpDetail()`.
- Produces: A 10-second detail-page polling loop active only for bound ERP tracking stages, with cleanup on unmount.

- [ ] **Step 1: Write the failing frontend regression assertions**

Assert the page source contains automatic polling lifecycle hooks, the automatic synchronization text, and an administrator-only retry condition.

- [ ] **Step 2: Run the focused frontend test**

Run: `npm.cmd test -- --run src/__tests__/inquiry-editor.spec.js`

Expected: FAIL because the page currently has no ERP polling lifecycle or automatic status text.

- [ ] **Step 3: Implement polling and UI states**

Use `onBeforeUnmount` to clear a `window.setInterval` created after mount. The polling function reads local API snapshots and silently updates `order`, `history`, and `erpDetail`. Replace the always-visible refresh button with an administrator-only retry button shown when `erpDetail.last_error` exists, and show the last automatic sync time.

- [ ] **Step 4: Run the focused frontend test**

Run: `npm.cmd test -- --run src/__tests__/inquiry-editor.spec.js`

Expected: PASS.

---

### Task 4: Full verification and delivery

**Files:**
- No additional source files.

- [ ] **Step 1: Run backend ERP tests**

Run: `python -m unittest backend.tests.test_erp_order_service backend.tests.test_erp_material_sync backend.tests.test_erp_kingdee_client -v`

- [ ] **Step 2: Run frontend tests and build**

Run: `npm.cmd test -- --run` and `npm.cmd run build` from `frontend`.

- [ ] **Step 3: Rebuild and verify Docker**

Run: `docker compose up -d --build backend frontend`, then verify `docker compose ps` and `Invoke-RestMethod http://127.0.0.1:8001/api/health`.

- [ ] **Step 4: Check the diff and commit once**

Run: `git diff --check`, stage only this task's source, test and docs, then create one Chinese commit such as `修复ERP节点后台自动刷新与前端状态同步`.
