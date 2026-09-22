# 订单基本信息修改 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将订单详情页的“查看资料”入口改为仅发起人和管理员可用的“信息修改”，支持修改客户、客户等级和数量而不改变流程。

**Architecture:** 在订单模块新增专用基本信息更新请求模型、服务函数和 `PUT /basic-info` 路由；详情查询返回 `can_edit_basic_info`，前端用弹窗表单调用独立 API。修改不写入 `OrderHistory`，不增加迁移。

**Tech Stack:** FastAPI、Pydantic v2、SQLAlchemy AsyncSession、Vue 3 Composition API、Naive UI、Vitest。

## Global Constraints

- 仅管理员或订单发起人可以修改。
- 客户必填；客户等级允许为空；数量允许为空但不得小于 0。
- 订单基本信息修改不改变阶段、节点、状态、版本或流转记录。
- 只暂存当前任务文件，不混入其他任务、临时文件或用户已有修改。
- 提交前执行相关测试、必要的构建验证和 `git diff --check`；提交摘要使用简明中文，默认不推送。

---

### Task 1: 后端基本信息修改契约与服务测试

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`

**Interfaces:**
- Produce `OrderBasicInfoUpdate` with `customer_name: str`, `customer_level: str | None`, `quantity: float | None`.
- Extend `OrderResponse` with `can_edit_basic_info: bool = False`.
- Tests will call the service function `service.update_order_basic_info(db, order, user, customer_name, customer_level, quantity)`.

- [ ] **Step 1: Write failing service tests**

Add tests covering creator and admin success, non-owner rejection, paused/terminated status allowance, blank customer rejection, negative quantity rejection, and unchanged `current_stage_code`, `current_node_id`, `status`, `version`.

- [ ] **Step 2: Run the focused backend test**

Run: `python -m pytest backend/tests/test_order_flow_lifecycle.py -k basic_info -v`

Expected: FAIL because the service function and request/response contract do not exist.

- [ ] **Step 3: Add the request and response fields**

Define `OrderBasicInfoUpdate` with `Field(..., min_length=1, max_length=128)` for customer name and `Field(default=None, ge=0)` for quantity. Add `can_edit_basic_info` to `OrderResponse`.

### Task 2: Implement the backend permission boundary and endpoint

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`

**Interfaces:**
- `service.update_order_basic_info(db, order, user, customer_name, customer_level, quantity) -> Order`.
- `PUT /api/orders/{order_id}/basic-info` accepts `schemas.OrderBasicInfoUpdate` and returns `schemas.OrderResponse`.
- Detail `GET /api/orders/{order_id}` sets `can_edit_basic_info` from the same permission rule.

- [ ] **Step 1: Implement the smallest service function**

Check `user.role == "admin" or order.created_by == user.id`; otherwise raise `PermissionError`. Strip customer fields, reject empty customer and negative quantity with `ValueError`, update only the three existing columns, flush, and do not create `OrderHistory` or increment `order.version`.

- [ ] **Step 2: Implement route-level error mapping and detail permission**

Call `_get_order_detail_access`, invoke the service function, refresh the order, and map `PermissionError` to 403 and `ValueError` to 409. Add the response permission field to the detail route.

- [ ] **Step 3: Run backend tests**

Run: `python -m pytest backend/tests/test_order_flow_lifecycle.py -k basic_info -v`

Expected: PASS.

### Task 3: Frontend API and order detail editor

**Files:**
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/order-detail-layout.spec.js`

**Interfaces:**
- `updateOrderBasicInfo(id, data)` calls `PUT /orders/${id}/basic-info`.
- The page uses `order.can_edit_basic_info` to display “信息修改”.

- [ ] **Step 1: Write failing frontend source tests**

Assert the page source contains “信息修改”, `can_edit_basic_info`, the three form fields, `updateOrderBasicInfo`, and no longer contains “查看资料”.

- [ ] **Step 2: Run the focused frontend test**

Run: `npm test -- --run frontend/src/__tests__/order-detail-layout.spec.js` from `frontend`.

Expected: FAIL because the page still contains the old button and no editor.

- [ ] **Step 3: Implement API and editor UI**

Replace the old top action with a conditional “信息修改” button. Add a Naive UI modal with customer text input, customer level text input, quantity number input, cancel and save actions. Initialize drafts from the order, call `updateOrderBasicInfo`, merge the response into `order`, close on success, and display API errors without losing drafts.

- [ ] **Step 4: Run the focused frontend test**

Run: `npm test -- --run frontend/src/__tests__/order-detail-layout.spec.js` from `frontend`.

Expected: PASS.

### Task 4: Full verification and delivery

**Files:**
- Review only the files changed by Tasks 1–3.

- [ ] **Step 1: Run backend order tests**

Run: `python -m pytest backend/tests/test_order_flow_lifecycle.py backend/tests/test_inquiry_workflow.py -v`.

- [ ] **Step 2: Run frontend tests and build**

Run: `npm test` and `npm run build` from `frontend`.

- [ ] **Step 3: Check the diff**

Run: `git diff --check` and inspect `git diff --stat` plus the task-specific diff. Confirm no migration, history insert, version increment, or unrelated ERP files are included.

- [ ] **Step 4: Commit the complete task once**

Stage only the task files and commit with: `git commit -m "支持订单基本信息修改"`.
