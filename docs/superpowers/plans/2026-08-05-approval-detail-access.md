# 订单审批明细分级查看 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 观察者可查看并默认展开当前审批节点的任意审批明细；普通审批用户只能查看本人所属审批节点的明细。

**Architecture:** 将原有完整流程响应拆为“全节点状态摘要”和“单节点受权明细”。摘要接口为每个节点返回 `can_view_detail`，节点明细接口在后端再次校验角色和节点归属；前端根据摘要控制可点击节点并按需加载明细。

**Tech Stack:** FastAPI、SQLAlchemy async、Pydantic、Python unittest、Vue 3、Naive UI、Vitest、Vue Test Utils。

## Global Constraints

- `viewer` 为观察者，可查看所有节点；`approver` 仅可查看本人被配置为审批人的节点；`admin` 保留既有全量管理访问。
- 无权节点的审批层级、审批人和记录不能出现在流程摘要响应中。
- 单节点详情接口必须服务端校验，普通用户请求非本人节点必须得到 `403`。
- 每项行为先新增失败测试并确认失败，再编写最小实现。
- 交付前必须重建 `damo-backend`、`damo-frontend` 容器，并在 `http://10.0.0.176/dashboard` 的浏览器会话中验证。

---

## 文件结构

- `backend/app/orders/schemas.py`：流程摘要节点的授权字段和单节点明细响应模型。
- `backend/app/orders/service.py`：流程状态摘要与单节点层级序列化。
- `backend/app/orders/routes.py`：统一订单详情访问范围校验、摘要授权计算、节点明细接口。
- `backend/tests/test_approval_workflow.py`：服务和路由的角色、节点授权回归测试。
- `frontend/src/api/orders.js`：单节点审批明细 API 客户端。
- `frontend/src/components/ApprovalFlow.vue`：可访问节点的点击、选中、禁用与无权提示。
- `frontend/src/components/ApprovalLevels.vue`：选中节点的明细展示和加载/空状态。
- `frontend/src/pages/OrderDetailPage.vue`：默认选中规则、明细请求和审批操作后的刷新。
- `frontend/src/__tests__/approval-workflow.spec.js`：流程节点交互、默认节点和明细切换测试。

### Task 1: 建立后端失败测试

**Files:**
- Modify: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Consumes: `service.get_order_approval_flow()`、新增的 `service.get_order_approval_node_detail()` 和订单路由。
- Produces: 角色授权、摘要脱敏、节点明细拒绝的测试契约。

- [ ] **Step 1: 编写流程摘要授权测试**

创建节点 1、2 的层级配置，其中普通用户仅绑定节点 1，观察者不依赖层级绑定。断言普通用户的摘要节点授权为 `[true, false]`，观察者为 `[true, true]`，且摘要节点不含 `levels`。

- [ ] **Step 2: 编写节点详情授权失败测试**

断言普通用户读取节点 1 的详情能取得层级，读取节点 2 时路由抛出 `HTTPException` 且状态码为 `403`；观察者读取节点 2 成功。

- [ ] **Step 3: 运行新增测试并确认失败**

Run: `python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_approval_flow_summary_marks_only_assigned_nodes_viewable tests.test_approval_workflow.ApprovalWorkflowTest.test_node_detail_rejects_unassigned_approver_and_allows_viewer -v`

Expected: FAIL，原因是现有摘要仍返回完整 `levels`，且尚无节点详情服务/路由。

### Task 2: 实现后端摘要与节点明细授权

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

**Interfaces:**
- Produces: `GET /api/orders/{order_id}/approval-flow` 返回 `can_view_detail`；`GET /api/orders/{order_id}/approval-flow/nodes/{node_id}/detail` 返回该节点的 `levels`。

- [ ] **Step 1: 添加响应模型**

为 `ApprovalFlowNode` 添加 `can_view_detail: bool` 和可选 `detail_denied_reason`，移除摘要中的 `levels`；新增 `ApprovalFlowNodeDetailResponse`，字段为 `order_id`、`node_id`、`name`、`status`、`version` 和 `levels`。

- [ ] **Step 2: 拆分服务层序列化**

保留节点状态计算，新增单节点级别的层级序列化 helper。`get_order_approval_flow()` 仅构建状态摘要；`get_order_approval_node_detail()` 复用该 helper 并仅返回所请求节点的完整层级、审批人和记录。

- [ ] **Step 3: 统一详情访问和节点授权**

提取路由内部订单访问范围校验，使订单、当前层级、历史、流程摘要和节点详情都先验证订单访问范围。流程摘要根据角色设置 `can_view_detail`：`admin`/`viewer` 全部可见，`approver` 仅 `_get_user_approver_node_ids()` 所在节点可见。节点详情接口对 `approver` 的非归属节点返回 `403`。

- [ ] **Step 4: 运行后端授权测试并确认通过**

Run: `python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_approval_flow_summary_marks_only_assigned_nodes_viewable tests.test_approval_workflow.ApprovalWorkflowTest.test_node_detail_rejects_unassigned_approver_and_allows_viewer -v`

Expected: PASS。

### Task 3: 建立前端失败测试

**Files:**
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Consumes: `ApprovalFlow` 的 `selected-node-id`、`node-select` 和授权节点数据；订单详情页的默认节点 helper。
- Produces: 节点可点击性、权限提示、默认选中规则的组件契约。

- [ ] **Step 1: 编写节点交互和默认选中测试**

测试 `ApprovalFlow`：有 `can_view_detail=true` 的节点可触发 `node-select`，无权限节点为禁用且带有“无权查看该节点审批明细”提示。新增 `defaultApprovalDetailNode()` 测试：观察者优先当前节点，普通用户优先可查看的当前节点/第一个本人节点，无授权节点返回 `null`。

- [ ] **Step 2: 运行前端新增测试并确认失败**

Run: `npm.cmd test -- --run src/__tests__/approval-workflow.spec.js`

Expected: FAIL，原因是流程卡片当前不可点击且未导出默认详情节点选择函数。

### Task 4: 实现前端节点明细交互

**Files:**
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/components/ApprovalFlow.vue`
- Modify: `frontend/src/components/ApprovalLevels.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

**Interfaces:**
- Consumes: 摘要节点 `{ node_id, status, can_view_detail }` 和 `getApprovalNodeDetail(id, nodeId)`。
- Produces: `selectedNodeId` 驱动的受权明细面板。

- [ ] **Step 1: 添加节点详情 API 客户端**

在 `orders.js` 导出：

```js
export function getApprovalNodeDetail(id, nodeId) {
  return api.get(`/orders/${id}/approval-flow/nodes/${nodeId}/detail`)
}
```

- [ ] **Step 2: 改造 ApprovalFlow**

将节点卡片改为语义化按钮。接收 `selectedNodeId`，对有权限节点发出 `node-select(node)`；无权限节点设置 `disabled`、`aria-disabled` 和 title。保留既有状态 class，并为选中节点增加 `selected` class。

- [ ] **Step 3: 改造订单详情页和明细组件**

加载流程摘要后使用 `defaultApprovalDetailNode(nodes, role)` 设置 `selectedNodeId`；观察者优先 `current` 节点。节点选择时调用节点详情接口，将返回的 `levels` 传给 `ApprovalLevels`。`ApprovalLevels` 直接显示选中节点名称、加载状态、层级列表或无权限/无数据提示。审批、驳回和流转完成后的 `load()` 重新计算默认节点并刷新详情。

- [ ] **Step 4: 运行前端测试并确认通过**

Run: `npm.cmd test -- --run src/__tests__/approval-workflow.spec.js`

Expected: PASS。

### Task 5: 完整验证、容器更新和浏览器验收

**Files:**
- Verify: `backend/tests/test_approval_workflow.py`、`frontend/src/__tests__/approval-workflow.spec.js`、生产容器和浏览器页面。

- [ ] **Step 1: 运行全部自动化测试和前端构建**

Run:

```powershell
python -m unittest discover -s tests -v
npm.cmd test -- --run
npm.cmd run build
git diff --check
```

Expected: 所有命令退出码为 0。

- [ ] **Step 2: 重建并启动生产容器**

Run: `docker compose up -d --build backend frontend`

Expected: `damo-backend` 和 `damo-frontend` 处于运行状态。

- [ ] **Step 3: 用浏览器验证**

在 `http://10.0.0.176/dashboard` 使用已有会话进入订单详情：观察者确认当前审批节点自动展开并可切换所有节点；普通用户确认仅本人节点可点击，其他节点禁用且无法读取明细。记录页面截图和请求结果。

- [ ] **Step 4: 提交实现**

Run:

```powershell
git add backend/app/orders/schemas.py backend/app/orders/service.py backend/app/orders/routes.py backend/tests/test_approval_workflow.py frontend/src/api/orders.js frontend/src/components/ApprovalFlow.vue frontend/src/components/ApprovalLevels.vue frontend/src/pages/OrderDetailPage.vue frontend/src/__tests__/approval-workflow.spec.js docs/superpowers/plans/2026-08-05-approval-detail-access.md
git commit -m "feat: 按角色限制审批节点明细查看"
```

Expected: 生成中文总结提交。
