# ERP 节点即时同步 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 订单进入 ERP 自动节点时立即且仅执行一次 ERP 同步，前端直接显示该次同步结果而不显示轮询倒计时。

**Architecture:** 在 `app.erp.service` 集中实现带数据库租约锁的同步协调函数，ERP 路由、订单流转路由和后台调度器全部调用它。协调函数在一次调用中处理连续 ERP 自动节点；前端移除轮询并在绑定或流转完成后重载已经落库的同步结果。

**Tech Stack:** FastAPI、SQLAlchemy AsyncSession、SQLite/MySQL 兼容 SQL、Vue 3 Composition API、Vitest、unittest。

## Global Constraints

- 使用 `erp_order_bindings.sync_lock_until` 作为订单级同步租约，所有触发来源共享。
- ERP 失败保留已有快照；同步锁在 `finally` 中释放。
- 后端权限仍在路由层校验；前端不能承担去重与权限职责。
- 前端不得保留可见十秒倒计时或 `setInterval` 轮询。
- 不修改当前工作区已有的日历、提醒配置相关文件。

---

### Task 1: ERP 同步协调与并发锁

**Files:**
- Modify: `backend/app/erp/service.py`
- Modify: `backend/app/erp/sync_scheduler.py`
- Test: `backend/tests/test_erp_order_service.py`

**Interfaces:**
- Produces: `refresh_current_erp_stage(db, order_id, gateway, trigger, material_interval_minutes) -> dict`.
- Produces: `{status: "syncing"}` when another call holds the order lock; otherwise preserves existing `advanced`, `waiting`, `failed`, and `skipped` statuses.

- [ ] **Step 1: Write the failing tests**

```python
result = await service.refresh_current_erp_stage(db, order_id, gateway=gateway, trigger="entry")
self.assertEqual("advanced", result["status"])
self.assertEqual(PLAN_ORDER_APPROVED, order.current_stage_code)

binding.sync_lock_until = datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=1)
result = await service.refresh_current_erp_stage(db, order_id, gateway=gateway, trigger="entry")
self.assertEqual("syncing", result["status"])
```

- [ ] **Step 2: Run the focused backend tests and verify they fail because the coordinator is missing**

Run: `python -m unittest backend.tests.test_erp_order_service -v`

- [ ] **Step 3: Implement the minimal coordination function**

```python
async def refresh_current_erp_stage(db, order_id, *, gateway, trigger, material_interval_minutes=15):
    if not await acquire_erp_sync_lock(db, order_id):
        return {"status": "syncing"}
    try:
        # call refresh_status_sync or refresh_material_sync for the current stage
        # continue only after an "advanced" result reaches another ERP stage
        ...
    finally:
        await release_erp_sync_lock(db, order_id)
```

- [ ] **Step 4: Route periodic synchronization through the coordinator**

```python
result = await erp_service.refresh_current_erp_stage(
    db, order.id, gateway=gateway, trigger="periodic",
    material_interval_minutes=runtime.material_sync_interval_minutes,
)
```

- [ ] **Step 5: Re-run the focused backend tests and verify they pass**

Run: `python -m unittest backend.tests.test_erp_order_service -v`

### Task 2: 在进入 ERP 节点时立即同步

**Files:**
- Modify: `backend/app/erp/routes.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/tests/test_erp_order_service.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`

**Interfaces:**
- Consumes: `refresh_current_erp_stage` from Task 1.
- Produces: ERP 绑定和人工流转进入 ERP 节点后，响应返回前已完成首次 ERP 同步。

- [ ] **Step 1: Write failing route/service-level tests**

```python
await routes.bind_erp_sales_order(order_id, body, db, actor, gateway)
self.assertNotEqual(ERP_ORDER_REVIEWED, order.current_stage_code)

updated = await complete_stage_route(order_id, body, db, actor, gateway)
self.assertIsNotNone((await db.execute(select(ErpSyncRun))).scalar_one_or_none())
```

- [ ] **Step 2: Run the focused tests and verify they fail because entry hooks are absent**

Run: `python -m unittest backend.tests.test_erp_order_service backend.tests.test_order_flow_lifecycle -v`

- [ ] **Step 3: Invoke the coordinator after a binding or completion reaches an ERP stage**

```python
if updated.current_stage_code in ERP_AUTO_SYNC_STAGES:
    await erp_service.refresh_current_erp_stage(
        db, updated.id, gateway=gateway, trigger="entry",
        material_interval_minutes=runtime.material_sync_interval_minutes,
    )
    await db.refresh(updated)
```

- [ ] **Step 4: Re-run the focused tests and verify they pass**

Run: `python -m unittest backend.tests.test_erp_order_service backend.tests.test_order_flow_lifecycle -v`

### Task 3: 前端即时状态展示

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/erp-status-visibility.spec.js`
- Modify: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- Consumes: bind and complete-stage responses that already contain/precede completed ERP synchronization.
- Produces: `erpSyncState` driven by request lifecycle, without a countdown or interval timer.

- [ ] **Step 1: Write failing source-level assertions**

```javascript
expect(pageSource).toContain('正在同步 ERP 数据')
expect(pageSource).not.toContain('erpPollCountdown')
expect(pageSource).not.toContain('下次检查')
expect(pageSource).not.toContain('window.setInterval')
```

- [ ] **Step 2: Run the focused Vitest files and verify they fail**

Run: `npm run test -- --run src/__tests__/erp-status-visibility.spec.js src/__tests__/inquiry-editor.spec.js`

- [ ] **Step 3: Remove timer polling and reload persisted results after binding/flow completion**

```js
async function completeStage(targetStageCode) {
  submitting.value = true
  try {
    await completeInquiryStage(props.id, payload)
    await load()
  } finally {
    submitting.value = false
  }
}
```

- [ ] **Step 4: Re-run the focused Vitest files and verify they pass**

Run: `npm run test -- --run src/__tests__/erp-status-visibility.spec.js src/__tests__/inquiry-editor.spec.js`

### Task 4: 全量验证与提交

**Files:**
- Modify: `docs/superpowers/specs/2026-09-24-erp-immediate-sync-design.md`
- Modify: `docs/superpowers/plans/2026-09-24-erp-immediate-sync.md`

- [ ] **Step 1: Run relevant backend tests**

Run: `python -m unittest backend.tests.test_erp_order_service backend.tests.test_erp_material_sync backend.tests.test_order_flow_lifecycle -v`

- [ ] **Step 2: Run relevant frontend tests and build**

Run: `npm run test -- --run src/__tests__/erp-status-visibility.spec.js src/__tests__/inquiry-editor.spec.js`

Run: `npm run build`

- [ ] **Step 3: Verify only task files are staged and check whitespace**

Run: `git diff --check`

- [ ] **Step 4: Create one Chinese commit containing code, tests, and these documents**

```bash
git add backend/app/erp/service.py backend/app/erp/sync_scheduler.py backend/app/erp/routes.py backend/app/orders/routes.py backend/tests/test_erp_order_service.py backend/tests/test_order_flow_lifecycle.py frontend/src/pages/OrderDetailPage.vue frontend/src/__tests__/erp-status-visibility.spec.js frontend/src/__tests__/inquiry-editor.spec.js docs/superpowers/specs/2026-09-24-erp-immediate-sync-design.md docs/superpowers/plans/2026-09-24-erp-immediate-sync.md
git commit -m "实现ERP节点即时同步"
```
