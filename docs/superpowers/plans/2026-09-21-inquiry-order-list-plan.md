# 询案字段与订单列表优化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为询案发起增加可选客户等级和数量，优化订单列表展示并移除重复的询案发起历史功能。

**Architecture:** 复用现有 `orders` 表和订单 API，在数据库中增加两个可空字段；询案创建接口通过 multipart 接收可选值，订单列表通过用户表关联创建人名称。Vue 页面只负责表单展示、列表列布局和路由入口，后端继续负责字段合法性与权限。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Alembic、Pydantic v2、Vue 3 Composition API、Naive UI、Vitest、pytest。

## Global Constraints

- 客户等级为自由输入文本，不使用固定下拉选项。
- 客户等级和数量均为非必填字段；数量填写后必须为大于或等于 0 的数值。
- 旧订单新增字段为空时正常返回，前端显示“—”。
- 当前节点只显示节点名称，不显示“人工节点”或“ERP 数据待同步”等附加说明。
- 订单列表不再显示分支进度。
- “询案发起历史”菜单、页面、API、后端查询逻辑和专用响应模型全部移除；订单及其创建记录、流转历史数据保留。
- 一个用户任务完成前不创建阶段性提交；代码、测试、迁移和相关文档一次提交。
- 只暂存当前任务文件，不混入工作区已有修改、临时文件或此前任务文档。
- 行为修改必须有相关测试；数据库字段修改必须包含 Alembic migration。
- 提交前执行相关测试、前端构建和 `git diff --check`；默认不推送远端。

---

### Task 1: 订单数据字段与询案创建接口

**Files:**
- Modify: `backend/app/orders/models.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/service.py`
- Create: `backend/app/db/migrations/versions/020_add_inquiry_customer_fields.py`
- Test: `backend/tests/test_inquiry_workflow.py`

**Interfaces:**
- Consumes: existing `POST /api/orders/inquiries` multipart request and `service.create_inquiry()`.
- Produces: nullable `Order.customer_level`, nullable `Order.quantity`, and matching `OrderResponse` fields.

- [ ] **Step 1: Write the failing backend tests**

Add tests to `InquiryWorkflowTest` that call the real service with the existing temporary upload fixture pattern:

```python
async def test_inquiry_creation_accepts_optional_customer_fields(self):
    async with self.sessions() as db:
        creator = User(
            wecom_userid="optional-fields-creator",
            display_name="Optional Fields",
            password_hash="",
            role="viewer",
            can_create_orders=True,
        )
        db.add(creator)
        await db.flush()
        upload = UploadFile(filename="optional.xlsx", file=BytesIO(b"xlsx-content"))
        with TemporaryDirectory() as temp_dir, patch(
            "app.orders.files.get_settings",
            return_value=SimpleNamespace(
                inquiry_staging_root=temp_dir,
                inquiry_archive_root=temp_dir,
                inquiry_max_file_bytes=20 * 1024 * 1024,
                inquiry_max_files=10,
            ),
        ):
            order = await service.create_inquiry(
                db,
                "XJ-OPTIONAL-001",
                "可选字段客户",
                [upload],
                creator,
                customer_level="  A级客户 ",
                quantity=12.5,
            )
        self.assertEqual("A级客户", order.customer_level)
        self.assertEqual(12.5, order.quantity)

async def test_inquiry_creation_allows_optional_customer_fields_to_be_omitted(self):
    async with self.sessions() as db:
        creator = User(
            wecom_userid="optional-fields-omitted",
            display_name="Optional Fields Omitted",
            password_hash="",
            role="viewer",
            can_create_orders=True,
        )
        db.add(creator)
        await db.flush()
        upload = UploadFile(filename="omitted.xlsx", file=BytesIO(b"xlsx-content"))
        with TemporaryDirectory() as temp_dir, patch(
            "app.orders.files.get_settings",
            return_value=SimpleNamespace(
                inquiry_staging_root=temp_dir,
                inquiry_archive_root=temp_dir,
                inquiry_max_file_bytes=20 * 1024 * 1024,
                inquiry_max_files=10,
            ),
        ):
            order = await service.create_inquiry(
                db,
                "XJ-OPTIONAL-002",
                "未填写等级客户",
                [upload],
                creator,
            )
        self.assertIsNone(order.customer_level)
        self.assertIsNone(order.quantity)
```

Add a direct service validation test that calls `create_inquiry(..., quantity=-1)` and expects `ValueError` containing `数量不能小于0`. Keep the existing required customer/inquiry/attachment assertions unchanged.

- [ ] **Step 2: Run the focused tests and verify the expected failure**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_inquiry_workflow.py -q
```

Expected: the new tests fail because `create_inquiry()` does not accept `customer_level`/`quantity` and `Order` has no corresponding attributes.

- [ ] **Step 3: Implement the minimal data and service changes**

Add nullable columns to `Order`:

```python
customer_level = Column(String(64), nullable=True)
quantity = Column(Float, nullable=True)
```

Extend `create_inquiry()` with keyword-only optional arguments after the existing `user` argument. Strip `customer_level`, convert an empty value to `None`, reject a non-`None` quantity below zero with `ValueError("数量不能小于0")`, and pass both values into `Order(...)`. Extend `OrderResponse` with `customer_level: Optional[str]`, `quantity: Optional[float]`, and `creator_name: Optional[str]`.

Change the route parameters to optional multipart fields:

```python
customer_level: str | None = Form(default=None),
quantity: float | None = Form(default=None),
```

Call the service with named arguments so existing callers remain compatible.

- [ ] **Step 4: Add the migration**

Create revision `020_add_inquiry_customer_fields` with `down_revision = "019_add_erp_runtime_config"`. The upgrade adds nullable `customer_level` (`sa.String(length=64)`) and nullable `quantity` (`sa.Float()`) to `orders`; the downgrade drops those two columns in reverse order. Do not update existing rows.

- [ ] **Step 5: Run the focused tests and verify they pass**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_inquiry_workflow.py -q
```

Expected: all inquiry workflow tests pass.

### Task 2: 订单列表返回创建人和新增字段

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/tests/test_order_search.py`

**Interfaces:**
- Consumes: `Order` fields from Task 1 and `User.display_name`.
- Produces: list items with `customer_level`, `quantity`, `creator_name`, and existing `created_at` while preserving the current `list_orders()` return shape and search/filter behavior.

- [ ] **Step 1: Write the failing list test**

Extend the existing admin seed order in `test_order_search.py` with `customer_level="A级"` and `quantity=8`, then add a user display-name assertion:

```python
async def test_list_orders_returns_customer_fields_and_creator_name(self):
    async with self.sessions() as db:
        admin = await db.get(User, self.admin_id)
        orders, total = await service.list_orders(db, admin)
        self.assertEqual(1, total)
        self.assertEqual("A级", orders[0].customer_level)
        self.assertEqual(8, orders[0].quantity)
        self.assertEqual("Admin", orders[0].creator_name)
        self.assertIsNotNone(orders[0].created_at)
```

- [ ] **Step 2: Run the list test and verify it fails**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_order_search.py -q
```

Expected: failure because the list query currently returns no creator display name and the seed model does not yet have the new fields.

- [ ] **Step 3: Implement the minimal list projection**

In `list_orders()`, outer join `User` on `Order.created_by == User.id` while retaining all existing filters, count subquery, ordering, offset, limit, and the list-of-`Order` return shape. For each `(order, creator_name)` row, attach the display name for response serialization; keep `Order` objects so existing callers such as `test_search_matches_project_number` continue to access `project_no`. In the detail route, query the creator display name by `Order.created_by` and assign it to `resp.creator_name` before returning. Update the route response construction only as needed for `OrderResponse.model_validate()` to read the added fields.

- [ ] **Step 4: Run backend list and inquiry tests**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_order_search.py backend/tests/test_inquiry_workflow.py -q
```

Expected: all selected backend tests pass.

### Task 3: 询案发起表单

**Files:**
- Modify: `frontend/src/pages/OrderCreatePage.vue`
- Modify: `frontend/src/api/orders.js` only if request serialization needs a focused helper change
- Create or Modify: `frontend/src/__tests__/inquiry-order-list.spec.js`

**Interfaces:**
- Consumes: optional multipart fields accepted by Task 1.
- Produces: form submission with `customer_level` and `quantity` only when supplied, with no customer/inquiry placeholder text.

- [ ] **Step 1: Write the failing frontend source tests**

Create `frontend/src/__tests__/inquiry-order-list.spec.js` with these imports and focused Vitest assertions against the page source:

```js
import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const createSource = fs.readFileSync(path.resolve(testDir, '../pages/OrderCreatePage.vue'), 'utf8')

it('adds optional customer level and quantity fields without input hints', () => {
  expect(createSource).toContain('customer_level')
  expect(createSource).toContain('quantity')
  expect(createSource).toContain('type="number"')
  expect(createSource).not.toContain('placeholder="请输入客户名称"')
  expect(createSource).not.toContain('placeholder="例如：XJ-202608-001"')
})

it('submits optional customer fields only when they have values', () => {
  expect(createSource).toContain("data.append('customer_level'")
  expect(createSource).toContain("data.append('quantity'")
})
```

- [ ] **Step 2: Run the focused frontend test and verify it fails**

Run from `frontend`:

```powershell
npm.cmd test -- --run src/__tests__/inquiry-order-list.spec.js
```

Expected: failure because the current create page has neither field and still contains both placeholders.

- [ ] **Step 3: Implement the minimal form behavior**

Add `customer_level: ''` and `quantity: null` to the reactive form. Render a normal text input and a number input without required rules. Remove the customer and inquiry placeholders. During submit, append trimmed customer level only when non-empty and append quantity only when non-empty; keep the existing required validation and file upload flow unchanged.

- [ ] **Step 4: Run the focused frontend test**

Run:

```powershell
npm.cmd test -- --run src/__tests__/inquiry-order-list.spec.js
```

Expected: PASS.

### Task 4: 订单列表列、节点文案和详情按钮

**Files:**
- Modify: `frontend/src/pages/OrderListPage.vue`
- Modify: `frontend/src/__tests__/inquiry-order-list.spec.js`

**Interfaces:**
- Consumes: `OrderResponse` fields from Tasks 1–2.
- Produces: the final readable table layout requested by the user.

- [ ] **Step 1: Extend the failing frontend tests**

Add source assertions:

```js
it('shows the requested order columns and removes branch progress copy', () => {
  for (const title of ['客户等级', '数量', '创建人', '创建时间']) expect(listSource).toContain(title)
  expect(listSource).not.toContain('分支进度')
  expect(listSource).not.toContain('人工节点')
  expect(listSource).not.toContain('ERP 数据待同步')
})

it('keeps the detail action readable', () => {
  expect(listSource).toContain("type: 'primary'")
  expect(listSource).not.toContain("secondary: true")
})
```

- [ ] **Step 2: Run the focused frontend test and verify the new assertions fail**

Run:

```powershell
npm.cmd test -- --run src/__tests__/inquiry-order-list.spec.js
```

Expected: failure because the current table still renders branch progress and node-source text and does not have the four requested columns.

- [ ] **Step 3: Implement the table changes**

Update the page description so it no longer mentions ERP branch progress. Replace the columns array with the confirmed order: inquiry/project, customer, customer level, quantity, current phase, current node, current handler, status, creator, created time, action. Render empty values as `—`; render current node as only `stageLabels[...] || nodeLabels[...]`; remove the ERP/manual set and branch-progress column. Set explicit widths/min-widths that add up to a horizontally scrollable but balanced table, and use a high-contrast primary button without the secondary style. Keep existing filters, pagination, navigation, and error handling.

- [ ] **Step 4: Run frontend tests and build**

Run from `frontend`:

```powershell
npm.cmd test
npm.cmd run build
```

Expected: Vitest and Vite build both exit with code 0.

### Task 5: Remove inquiry entry history from frontend and backend

**Files:**
- Delete: `frontend/src/pages/EntryHistoryPage.vue`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/utils/order-navigation.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/__tests__/order-navigation.spec.js`
- Delete: `frontend/src/__tests__/history-pages.spec.js`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/tests/test_order_search.py`

**Interfaces:**
- Consumes: order list as the sole UI entry point for the overlapping data.
- Produces: no frontend route/menu/API or backend endpoint/model/service for inquiry entry history.

- [ ] **Step 1: Write the failing removal assertions**

Add these source reads and assertions to the focused frontend test, and update the existing regression test so it verifies the intended absence:

```js
const layoutSource = fs.readFileSync(path.resolve(testDir, '../components/Layout.vue'), 'utf8')
const routerSource = fs.readFileSync(path.resolve(testDir, '../router/index.js'), 'utf8')
const orderApiSource = fs.readFileSync(path.resolve(testDir, '../api/orders.js'), 'utf8')

it('removes the duplicate inquiry entry history surface', () => {
  expect(layoutSource).not.toContain('询案发起历史')
  expect(routerSource).not.toContain('EntryHistory')
  expect(orderApiSource).not.toContain('entryHistory')
})
```

Add a backend regression test that imports the orders router and asserts no registered route path ends with `/entry-history`.

- [ ] **Step 2: Run the focused tests and verify they fail**

Run:

```powershell
npm.cmd test -- --run src/__tests__/inquiry-order-list.spec.js src/__tests__/frontend-fixes.spec.js
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_order_search.py -q
```

Expected: frontend source assertions fail while the backend test fails until the route is removed.

- [ ] **Step 3: Remove the feature code**

Remove the history menu condition, route definition and `entryHistory` guard; remove the API function and delete the page source. Remove the backend route block, the two history response classes, and `get_entry_history()`. Do not remove order history APIs or database rows.

- [ ] **Step 4: Run the focused tests and verify removal**

Run:

```powershell
npm.cmd test -- --run src/__tests__/inquiry-order-list.spec.js src/__tests__/frontend-fixes.spec.js
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests/test_order_search.py backend/tests/test_inquiry_workflow.py -q
```

Expected: all selected tests pass and no `/entry-history` route is registered.

### Task 6: Full verification and single delivery commit

**Files:**
- Inspect: all files changed by Tasks 1–5 plus existing working-tree status
- Include: `docs/superpowers/specs/2026-09-21-inquiry-order-list-design.md`
- Include: `docs/superpowers/plans/2026-09-21-inquiry-order-list-plan.md`

- [ ] **Step 1: Run the backend test suite**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend/tests -q
```

Expected: exit code 0 with zero failures.

- [ ] **Step 2: Run the frontend test suite and production build**

Run from `frontend`:

```powershell
npm.cmd test
npm.cmd run build
```

Expected: both commands exit with code 0.

- [ ] **Step 3: Validate migration and diff hygiene**

Run:

```powershell
$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m alembic upgrade head
git diff --check
git status --short
```

Expected: migration completes, `git diff --check` prints no errors, and status is reviewed so only current-task files are staged; existing user modifications remain unstaged.

- [ ] **Step 4: Stage only this task and create one Chinese commit**

After reviewing `git diff`, stage only the current task's model, schema, route, service, migration, frontend, tests, design, and plan files. Do not stage the pre-existing modified files unless they are part of this task's actual diff; do not stage unrelated untracked documents. Create exactly one commit:

```powershell
git add backend/app/orders/models.py backend/app/orders/schemas.py backend/app/orders/routes.py backend/app/orders/service.py backend/app/db/migrations/versions/020_add_inquiry_customer_fields.py backend/tests/test_inquiry_workflow.py backend/tests/test_order_search.py frontend/src/pages/OrderCreatePage.vue frontend/src/pages/OrderListPage.vue frontend/src/components/Layout.vue frontend/src/router/index.js frontend/src/api/orders.js frontend/src/__tests__/inquiry-order-list.spec.js frontend/src/__tests__/frontend-fixes.spec.js docs/superpowers/specs/2026-09-21-inquiry-order-list-design.md docs/superpowers/plans/2026-09-21-inquiry-order-list-plan.md
git commit -m "优化询案字段与订单列表"
```

The commit must not include the already-existing `backend/app/orders/service.py` and `frontend/src/pages/OrderListPage.vue` changes unless the final diff confirms they are part of this request; if they overlap, preserve them and stage only the combined current-task result.
