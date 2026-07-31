# Approval Workflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add permission-controlled order entry, strict approval authorization, actionable approval queues, explicit final-level routing, and a clear approval-flow UI.

**Architecture:** Extend the existing user model with an independent order-entry capability while keeping the three current roles. Keep the six-node workflow and versioned level snapshots; add orphan reconciliation and derive actionable work from `order_current_levels`. Expose one approval-flow response used by the order detail page.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, MySQL 8, Vue 3, Naive UI, Vitest

## Global Constraints

- Work in the current `pgr` checkout and preserve unrelated `README.md` changes.
- Keep node IDs 1 through 6; rename node 1 to `订单初审`.
- Administrators never approve; viewers may approve only when assigned to the current level/version.
- Creators never approve their own orders.
- Existing in-flight snapshots remain bound to their original level version.
- All behavior changes start with a failing test.

---

### Task 1: User Order-Entry Permission

**Files:**
- Create: `backend/app/db/migrations/versions/006_add_order_entry_permission.py`
- Modify: `backend/app/auth/models.py`
- Modify: `backend/app/auth/routes.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `backend/app/admin/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Produces: `User.can_create_orders: bool` and the same field in auth/admin responses.

- [ ] Add failing schema and permission tests.
- [ ] Run `python -m pytest tests/test_approval_workflow.py -q` and confirm failure.
- [ ] Add migration, model field, response fields, and admin update handling.
- [ ] Run the focused backend tests and confirm pass.

### Task 2: Approval Authorization and Actionable Queue

**Files:**
- Modify: `backend/app/auth/middleware.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Produces: strict `can_approve()` and `my_nodes_only` behavior based on current level/version.

- [ ] Add failing tests for administrator denial, assigned-viewer approval, creator denial, current-level approval, and later-level invisibility.
- [ ] Confirm the tests fail for the current implementation.
- [ ] Restrict `require_approver`, remove the administrator bypass, reject self-approval, and join the current level for actionable queries.
- [ ] Run focused tests and confirm pass.

### Task 3: Order Creation and Orphan Reconciliation

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/admin/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Produces: `reconcile_orphan_orders_for_node(db, node_id)` and validated order creation.

- [ ] Add failing tests for missing entry permission, missing L1, insufficient eligible approvers, OCL creation, orphan reconciliation, idempotency, and snapshot preservation.
- [ ] Confirm expected failures.
- [ ] Implement validation and reconciliation after node publishes.
- [ ] Run focused tests and confirm pass.

### Task 4: Explicit Final-Level Routing and Flow Response

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Produces: `GET /api/orders/{id}/approval-flow`.
- Produces: approval responses that require `target_node_id` only when the current action completes the node.

- [ ] Add failing tests for flow payload, final-level confirmation, invalid targets, final-node completion, and non-final approvals.
- [ ] Confirm expected failures.
- [ ] Implement flow serialization and strict routing validation without a default target.
- [ ] Run focused tests and confirm pass.

### Task 5: Order Entry Frontend

**Files:**
- Create: `frontend/src/pages/OrderCreatePage.vue`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/stores/user.js`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Consumes: `user.can_create_orders` and `POST /api/orders`.
- Produces: permission-gated `/orders/create`.

- [ ] Add failing component/router/API tests.
- [ ] Run `npm.cmd test -- approval-workflow.spec.js` and confirm failure.
- [ ] Implement the route, navigation command, form, validation, and submission.
- [ ] Run focused frontend tests and confirm pass.

### Task 6: Approval Flow and Multi-Level Details

**Files:**
- Create: `frontend/src/components/ApprovalFlow.vue`
- Create: `frontend/src/components/ApprovalLevels.vue`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/pages/ApprovalPage.vue`
- Modify: `frontend/src/utils/constants.js`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Consumes: `GET /api/orders/{id}/approval-flow` and allowed targets.
- Produces: responsive flow arrows, collapsible levels, and routing confirmation modal.

- [ ] Add failing rendering and interaction tests.
- [ ] Confirm expected failures.
- [ ] Implement status-colored nodes, responsive arrows, collapsed level details, and mandatory target confirmation.
- [ ] Run focused frontend tests and confirm pass.

### Task 7: Migration, Data Repair, and Full Verification

**Files:**
- Modify only if required by test findings.

**Interfaces:**
- Consumes: all previous tasks.
- Produces: migrated runtime database and verified existing orders.

- [ ] Run `alembic upgrade head` in the backend container.
- [ ] Re-save or reconcile node 1 and verify all five pending orders have OCL rows.
- [ ] Run complete backend and frontend tests.
- [ ] Build the frontend.
- [ ] Verify health, login, order entry permissions, approval visibility, flow expansion, and final routing in the browser.
