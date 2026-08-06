# 订单详情智能返回 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为订单详情提供稳定的返回入口，并恢复订单管理、录入历史、我的审批和审批历史的来源上下文。

**Architecture:** 前端新增一个纯导航工具，统一生成“订单详情 + 返回来源”路由并校验返回地址。订单详情读取该来源并显示返回按钮；每个可进入详情的页面都将当前完整路由作为来源传入。列表页面把可恢复的筛选和分页状态同步到 URL 查询参数，详情返回时直接使用来源地址恢复界面。

**Tech Stack:** Vue 3、Vue Router 4、Vitest、Naive UI。

## Global Constraints

- 仅为订单详情增加返回按钮；一级页面继续使用侧栏导航。
- 仅允许返回内部白名单页面：`/orders`、`/orders/entry-history`、`/approval`、`/approval-history`。
- 缺失、非法或外部返回地址一律回退至 `/orders`。
- 不修改后端 API 或数据库。

---

### Task 1: 统一订单详情来源路由

**Files:**
- Create: `frontend/src/utils/order-navigation.js`
- Test: `frontend/src/__tests__/order-navigation.spec.js`

**Interfaces:**
- Produces: `orderDetailLocation(orderId, returnTo)`，返回 Vue Router location。
- Produces: `resolveOrderDetailReturnTo(returnTo)`，返回安全的内部来源地址或 `/orders`。
- Produces: `buildReturnPath(path, query)`，将当前列表状态编码为来源地址。

- [ ] **Step 1: Write the failing test**

```js
expect(orderDetailLocation(37, '/approval')).toEqual({
  name: 'OrderDetail',
  params: { id: 37 },
  query: { return_to: '/approval' },
})
expect(resolveOrderDetailReturnTo('/orders?page=2')).toBe('/orders?page=2')
expect(resolveOrderDetailReturnTo('https://example.com')).toBe('/orders')
expect(buildReturnPath('/orders', { search: 'ACME', page: 2 }))
  .toBe('/orders?search=ACME&page=2')
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- order-navigation.spec.js` from `frontend/`.

Expected: FAIL because `order-navigation.js` does not exist.

- [ ] **Step 3: Write minimal implementation**

```js
const allowedReturnPaths = new Set(['/orders', '/orders/entry-history', '/approval', '/approval-history'])

export function orderDetailLocation(orderId, returnTo) {
  return { name: 'OrderDetail', params: { id: orderId }, query: { return_to: returnTo } }
}

export function resolveOrderDetailReturnTo(returnTo) {
  const target = new URL(returnTo, 'http://internal')
  return returnTo?.startsWith('/') && allowedReturnPaths.has(target.pathname)
    ? target.pathname + target.search
    : '/orders'
}
```

The implementation must reject nested detail routes, protocol-relative URLs, and external URLs in addition to supporting only exact whitelist paths.

- [ ] **Step 4: Run test to verify it passes**

Run: `npm.cmd test -- order-navigation.spec.js` from `frontend/`.

Expected: PASS.

### Task 2: 传递来源并恢复列表上下文

**Files:**
- Modify: `frontend/src/pages/OrderListPage.vue`
- Modify: `frontend/src/pages/EntryHistoryPage.vue`
- Modify: `frontend/src/pages/ApprovalPage.vue`
- Modify: `frontend/src/pages/ApprovalHistoryPage.vue`
- Modify: `frontend/src/pages/OrderCreatePage.vue`
- Test: `frontend/src/__tests__/order-navigation.spec.js`

**Interfaces:**
- Consumes: `orderDetailLocation(orderId, returnTo)`。
- Produces: 每个详情入口携带 `return_to` 查询参数。

- [ ] **Step 1: Write the failing test**

```js
expect(buildReturnPath('/orders', { search: 'ACME', node: 3, page: 2, page_size: 50 }))
  .toBe('/orders?search=ACME&node=3&page=2&page_size=50')
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- order-navigation.spec.js` from `frontend/`.

Expected: FAIL because the list-context helper is not exported.

- [ ] **Step 3: Write minimal implementation**

```js
router.push(orderDetailLocation(row.id, route.fullPath))
```

Synchronize order management's search, node, page, and page size to its query string. Synchronize entry history's search, status, date range, page, and page size and approval history's pagination to their query strings. Rehydrate those values before fetching data. Keep My Approval unfiltered and pass its own `route.fullPath`; after order creation, pass `/orders` as the safe return destination.

- [ ] **Step 4: Run test to verify it passes**

Run: `npm.cmd test -- order-navigation.spec.js` from `frontend/`.

Expected: PASS.

### Task 3: 在订单详情增加返回操作并完成验证

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`
- Test: `frontend/src/__tests__/order-navigation.spec.js`

**Interfaces:**
- Consumes: `resolveOrderDetailReturnTo(route.query.return_to)`。
- Produces: 标题区“返回”按钮，点击后 `router.push(returnTo)`。

- [ ] **Step 1: Write the failing test**

```js
expect(resolveOrderDetailReturnTo(undefined)).toBe('/orders')
expect(resolveOrderDetailReturnTo('/approval-history?page=2')).toBe('/approval-history?page=2')
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm.cmd test -- order-navigation.spec.js` from `frontend/`.

Expected: PASS as a regression check after Task 1.

- [ ] **Step 3: Write minimal implementation**

```vue
<template #header-extra>
  <n-button quaternary size="small" @click="goBack">返回</n-button>
</template>
```

```js
function goBack() {
  router.push(resolveOrderDetailReturnTo(route.query.return_to))
}
```

- [ ] **Step 4: Run tests and build**

Run: `npm.cmd test` and `npm.cmd run build` from `frontend/`.

Expected: all tests pass and Vite build succeeds.

- [ ] **Step 5: Browser verification and commit**

Verify that the deployed order detail page renders the 返回 button and that direct access returns to `/orders`. Verify each available list entry returns to its original query URL. Rebuild the frontend container, then commit with:

```bash
git add frontend/src docs/superpowers/plans/2026-08-06-order-detail-return-navigation.md
git commit -m "feat: 增加订单详情智能返回"
```
