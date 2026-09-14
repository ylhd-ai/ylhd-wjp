# 流转历史摘要展示 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在订单详情页以简洁时间轴展示关键流转，同时通过下拉保留每一条原始历史记录。

**Architecture:** 仅修改前端 `OrderDetailPage.vue`。将原始 `OrderHistory` 按节点内审批归并到紧随其后的跨节点流转或驳回事件；创建、跨节点通过、驳回、跳过为时间轴主项。每个主项的下拉明细保留原始操作、操作人、意见与时间，未归并的节点内记录在末尾单独成组，确保不丢失历史。

**Tech Stack:** Vue 3、Naive UI、Vitest、Vue Test Utils。

## Global Constraints

- 不修改 `order_history`、审批记录或任何后端接口。
- 概览显示总操作次数、驳回次数与订单当前节点/状态。
- 时间轴主项只显示创建、跨节点流转、驳回、跳过和未归并的节点内审批组。
- 每个主项使用 Naive UI 折叠面板展示对应的完整原始步骤。

---

### Task 1: 原始历史归并函数与前端回归测试

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue:120-190`
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Produces: `buildHistoryTimeline(history: Array<OrderHistoryResponse>): Array<{ id: string|number, action: string, title: string, operatorName: string, comment: string, createdAt: string, details: Array<OrderHistoryResponse> }>`。
- Consumes: `nodeLabels` 与现有 `formatHistoryTitle`、`historyItemType`、`historyIcon`。

- [ ] **Step 1: 写入失败测试**

```js
it('groups same-node approvals into the next transition and keeps every raw record', () => {
  const history = [
    { id: 1, action: 'submit', from_node: 0, to_node: 1, operator_name: '录入人' },
    { id: 2, action: 'approve', from_node: 1, to_node: 1, operator_name: '审批人1' },
    { id: 3, action: 'approve', from_node: 1, to_node: 3, operator_name: '审批人2' },
    { id: 4, action: 'reject', from_node: 3, to_node: 1, operator_name: '审批人1' },
  ]
  const timeline = buildHistoryTimeline(history)
  expect(timeline).toHaveLength(3)
  expect(timeline[1].details.map(item => item.id)).toEqual([2, 3])
  expect(timeline.flatMap(item => item.details).map(item => item.id).sort()).toEqual([1, 2, 3, 4])
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm.cmd test -- src/__tests__/approval-workflow.spec.js`

Expected: FAIL，提示 `buildHistoryTimeline` 尚未导出。

- [ ] **Step 3: 实现最小归并逻辑**

```js
export function buildHistoryTimeline(history) {
  const pendingByNode = new Map()
  const timeline = []
  for (const item of history) {
    if (item.action === 'approve' && item.from_node && item.from_node === item.to_node) {
      pendingByNode.set(item.from_node, [...(pendingByNode.get(item.from_node) || []), item])
      continue
    }
    const pending = item.from_node ? pendingByNode.get(item.from_node) || [] : []
    if (item.from_node) pendingByNode.delete(item.from_node)
    timeline.push({ ...item, details: [...pending, item] })
  }
  return timeline
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npm.cmd test -- src/__tests__/approval-workflow.spec.js`

Expected: PASS。

### Task 2: 订单详情时间轴与概览界面

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue:27-35, 130-205, 294-310`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Consumes: `buildHistoryTimeline(history)` 作为模板中的 `historyTimeline`。
- Produces: 概览卡、关键流转时间轴和每条主项的隐藏下拉步骤。

- [ ] **Step 1: 写入失败测试**

```js
it('creates an ungrouped terminal entry for same-node approvals', () => {
  const timeline = buildHistoryTimeline([
    { id: 10, action: 'approve', from_node: 6, to_node: 6, operator_name: '审批人2' },
  ])
  expect(timeline).toEqual([expect.objectContaining({ id: 'pending-6', details: [expect.objectContaining({ id: 10 })] })])
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm.cmd test -- src/__tests__/approval-workflow.spec.js`

Expected: FAIL，末尾节点内审批尚未生成可展示主项。

- [ ] **Step 3: 使用归并结果渲染概览和下拉明细**

```vue
<n-card class="history-overview" size="small">
  <n-text>流转概览</n-text>
  <n-text depth="3">{{ history.length }} 次操作 · {{ history.filter(item => item.action === 'reject').length }} 次驳回</n-text>
  <n-text depth="3">当前：{{ currentNodeName }} · {{ statusText }}</n-text>
</n-card>
<n-timeline-item v-for="item in historyTimeline" :key="item.id" :title="formatHistoryTitle(item)">
  <n-collapse><n-collapse-item title="查看详细步骤"><div v-for="detail in item.details" :key="detail.id">{{ formatHistoryStep(detail) }}</div></n-collapse-item></n-collapse>
</n-timeline-item>
```

同时在 `buildHistoryTimeline` 返回前补充未归并记录，避免当前节点内的审批动作被隐藏：

```js
for (const [nodeId, details] of pendingByNode) {
  timeline.push({
    id: `pending-${nodeId}`,
    action: 'approve',
    from_node: nodeId,
    to_node: nodeId,
    details,
  })
}
```

- [ ] **Step 4: 运行前端测试与生产构建**

Run: `npm.cmd test`

Expected: 全部 PASS。

Run: `npm.cmd run build`

Expected: 构建成功。

### Task 3: 容器更新与浏览器验收

**Files:**
- Modify: 无。

**Interfaces:**
- Consumes: 已通过测试和构建的前端产物。
- Produces: 更新后的 `damo-frontend` 容器与人工浏览器验收记录。

- [ ] **Step 1: 重建前端容器**

Run: `docker compose up -d --build frontend`

Expected: `damo-frontend` 处于 `Up`。

- [ ] **Step 2: 浏览器验收**

Run: 在 `http://10.0.0.176/orders/37` 强制刷新页面。

Expected: 显示流转概览；时间轴没有“关键流转 / 全部记录”按钮；节点内审批默认折叠；展开任一“查看详细步骤”可看到操作人、意见、时间和原始步骤。

- [ ] **Step 3: 提交**

```bash
git add frontend/src/pages/OrderDetailPage.vue frontend/src/__tests__/approval-workflow.spec.js docs/superpowers/plans/2026-08-05-flow-history-summary.md
git commit -m "feat: 简化订单流转历史展示"
```
