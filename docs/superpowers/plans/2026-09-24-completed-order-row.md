# Completed Order Row Highlight Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在订单列表中以淡绿色整行突出显示状态为 `completed` 的订单。

**Architecture:** `OrderListPage.vue` 根据稳定状态编码生成行类。`OrderTable.vue` 新增一个可选的 `rowClassName` 透传属性，继续由 Naive UI 的 `n-data-table` 处理实际行类。样式限定在订单列表卡片内，避免影响历史页面。

**Tech Stack:** Vue 3 Composition API、Naive UI、Vitest。

## Global Constraints

- 仅 `status === 'completed'` 的订单添加高亮。
- 默认背景使用 `#effaf3`，悬停背景使用 `#e3f6ea`。
- 不改变“详情”按钮的 `primary` 样式或其他页面的订单表格。
- 先写失败测试，再写最小实现并执行前端构建。

---

### Task 1: 已结案订单行样式

**Files:**
- Create: `frontend/src/__tests__/order-list-completed-row.spec.js`
- Modify: `frontend/src/components/OrderTable.vue`
- Modify: `frontend/src/pages/OrderListPage.vue`

**Interfaces:**
- Consumes: 订单行对象的 `status: string`。
- Produces: `orderRowClassName(row): string`，当状态为 `completed` 时返回 `completed-order-row`，否则返回空字符串。

- [ ] **Step 1: Write the failing test**

```js
expect(pageSource).toContain(':row-class-name="orderRowClassName"')
expect(pageSource).toContain("row.status === 'completed' ? 'completed-order-row' : ''")
expect(tableSource).toContain(':row-class-name="rowClassName"')
expect(pageSource).toContain('background: #effaf3')
expect(pageSource).toContain('background: #e3f6ea')
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm.cmd run test -- --run src/__tests__/order-list-completed-row.spec.js`

Expected: FAIL，因为行类和浅绿色样式尚未实现。

- [ ] **Step 3: Write minimal implementation**

```vue
<OrderTable :row-class-name="orderRowClassName" />
```

```js
const orderRowClassName = row => row.status === 'completed' ? 'completed-order-row' : ''
```

```css
.order-list-card :deep(.n-data-table-tr.completed-order-row .n-data-table-td) { background: #effaf3; }
.order-list-card :deep(.n-data-table-tr.completed-order-row:hover .n-data-table-td) { background: #e3f6ea; }
```

- [ ] **Step 4: Run test and build to verify it passes**

Run: `npm.cmd run test -- --run src/__tests__/order-list-completed-row.spec.js`

Expected: PASS.

Run: `npm.cmd run build`

Expected: 前端生产构建成功。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/OrderTable.vue frontend/src/pages/OrderListPage.vue frontend/src/__tests__/order-list-completed-row.spec.js docs/superpowers/specs/2026-09-24-completed-order-row-design.md docs/superpowers/plans/2026-09-24-completed-order-row.md
git commit -m "突出显示已结案订单"
```
