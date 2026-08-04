# 审批流转修复 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** 修复审批驳回回退、通过默认下一节点和跨节点跳过状态展示，并保留显式目标选择能力。

**Architecture:** 后端在审批服务层统一计算默认目标并持久化 skip 历史；流程查询按当前节点、完成历史和跳过历史生成节点状态。前端负责预选第一个合法目标、默认上一节点驳回，并展示 skipped 状态和跳过历史。

**Tech Stack:** FastAPI, SQLAlchemy async, SQLite/MySQL, Python unittest, Vue 3, Naive UI, Vitest, Vue Test Utils。

## Global Constraints

- POST /orders/{order_id}/approve 保持现有请求格式兼容。
- target_node_id 省略时由后端选择第一个合法目标；显式非法目标仍返回 409。
- reject_target 省略时使用 prev_node；第一节点无上一节点时整体驳回。
- GET /orders/{order_id}/approval-flow 新增节点状态值 skipped。
- 不新增数据库迁移；order_history.action 已为字符串字段。
- 每个行为先写失败测试并观察预期失败，再写最小生产代码。

---

## 文件结构

- backend/tests/test_approval_workflow.py：后端默认流转、驳回和跳过历史回归测试。
- backend/app/orders/service.py：默认目标、默认驳回、跳过历史和流程状态计算。
- backend/app/orders/models.py：更新 OrderHistory.action 注释。
- frontend/src/pages/OrderDetailPage.vue：默认目标/驳回选择及跳过历史文案。
- frontend/src/components/ApprovalFlow.vue：渲染 skipped 状态。
- frontend/src/__tests__/approval-workflow.spec.js：前端默认目标、跳过状态和历史测试。

### Task 1: 建立后端失败回归测试

**Files:**
- Modify: backend/tests/test_approval_workflow.py，追加测试方法。

**Interfaces:**
- Consumes: service.approve_order_at_level()、service.get_order_approval_flow()、OrderCurrentLevel、NodeTransition。
- Produces: 生产代码必须支持的默认目标、默认驳回、skip 历史和 skipped 状态契约。

- [ ] **Step 1: 写默认目标和跳过历史的失败测试**

追加一个最小路由 fixture（节点 1、2、3，各有 L1，审批人绑定三节点，配置 1→2、1→3，订单当前为节点 1），并加入：

~~~
async def test_approval_without_target_uses_first_configured_transition(self):
    # 创建 order/current_level，并按 NodeTransition.id 先插入 1->2、再插入 1->3
    updated = await service.approve_order_at_level(db, order, approver, action="approve")
    self.assertEqual(2, updated.current_node_id)
~~~

再用同一 fixture 显式提交 target_node_id=3：

~~~
updated = await service.approve_order_at_level(
    db, order, approver, action="approve", target_node_id=3
)
skip_rows = (await db.execute(select(OrderHistory).where(
    OrderHistory.order_id == order.id, OrderHistory.action == "skip"
))).scalars().all()
self.assertEqual([2], [row.from_node for row in skip_rows])
flow = await service.get_order_approval_flow(db, order.id)
self.assertEqual("skipped", flow["nodes"][1]["status"])
self.assertEqual("current", flow["nodes"][2]["status"])
~~~

- [ ] **Step 2: 写默认驳回失败测试**

构造节点 2 当前订单、节点 1→2 的历史和节点 2 L1 的 OrderCurrentLevel：

~~~
updated = await service.approve_order_at_level(db, order, approver, action="reject")
self.assertEqual(1, updated.current_node_id)
self.assertEqual("pending", updated.status)
current = await db.get(OrderCurrentLevel, order.id)
self.assertEqual(level1.id, current.current_level_id)
~~~

另加首节点驳回：

~~~
updated = await service.approve_order_at_level(db, order_at_node_1, approver, action="reject")
self.assertEqual("rejected", updated.status)
self.assertEqual(1, updated.current_node_id)
~~~

- [ ] **Step 3: 运行新增后端测试确认按预期失败**

Run:

~~~
python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_approval_without_target_uses_first_configured_transition tests.test_approval_workflow.ApprovalWorkflowTest.test_rejection_without_target_returns_to_previous_node_level_one tests.test_approval_workflow.ApprovalWorkflowTest.test_rejection_at_first_node_rejects_the_order -v
~~~

Expected: 行为断言失败，原因分别是当前代码要求显式下一节点、默认驳回留在当前节点、首节点驳回路径未按新规则处理。若是导入或 fixture 错误，先修正测试 setup，不能把错误改成跳过断言。

### Task 2: 实现后端默认流转、驳回和跳过状态

**Files:**
- Modify: backend/app/orders/service.py（_get_allowed_transitions、approve_order、_handle_level_approve、_handle_level_reject、get_order_approval_flow）。
- Modify: backend/app/orders/models.py（OrderHistory.action 注释）。
- Test: backend/tests/test_approval_workflow.py。

**Interfaces:**
- Consumes: Task 1 的测试和现有节点级别模型。
- Produces: 缺省目标回退、prev_node 驳回、skip 历史以及 skipped 流程状态。

- [ ] **Step 1: 实现配置顺序与默认目标**

将合法目标查询固定为配置插入顺序：

~~~
async def _get_allowed_transitions(db: AsyncSession, from_node: int) -> list[int]:
    result = await db.execute(
        select(NodeTransition.to_node)
        .where(NodeTransition.from_node == from_node)
        .order_by(NodeTransition.id.asc())
    )
    return [row[0] for row in result.all()]
~~~

在 _handle_level_approve 完成当前节点时，保留最终节点直接完成；非最终节点使用 target_node_id if target_node_id is not None else allowed[0]，再校验目标属于 allowed。旧订单的 approve_order 兼容路径也用同样的缺省目标逻辑，显式非法目标仍抛出现有 ValueError。

- [ ] **Step 2: 运行默认目标测试确认通过**

~~~
python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_approval_without_target_uses_first_configured_transition -v
~~~

Expected: PASS。

- [ ] **Step 3: 实现默认回到上一节点**

将 _handle_level_reject 的 target 改为 reject_target or "prev_node"。查询最近一条从其他节点进入当前节点的 approve 历史；找到时加载上一节点 L1、更新 order.current_node_id 和 OrderCurrentLevel；找不到时将订单设为 rejected 并保持当前节点号，ocl.level_status = "rejected"。现有显式 current_node_start 与 prev_level 分支继续保留，所有路径写入 reject 历史。

~~~
target = reject_target or "prev_node"
ocl.level_status = "rejected"
if target == "prev_node":
    prev_node = await db.scalar(
        select(OrderHistory.from_node).where(
            OrderHistory.order_id == order.id,
            OrderHistory.action == "approve",
            OrderHistory.to_node == current_level.node_id,
            OrderHistory.from_node != current_level.node_id,
        ).order_by(OrderHistory.id.desc()).limit(1)
    )
    if prev_node is None:
        order.status = "rejected"
        order.version += 1
        await db.flush()
        return order
    first_of_prev = await _get_first_level_of_node(db, prev_node)
    if first_of_prev is None:
        raise ValueError("上一节点未配置级别")
    order.current_node_id = prev_node
    order.status = "pending"
    await _activate_order_level(db, order, first_of_prev)
~~~

- [ ] **Step 4: 运行驳回测试确认通过**

~~~
python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_rejection_without_target_returns_to_previous_node_level_one tests.test_approval_workflow.ApprovalWorkflowTest.test_rejection_at_first_node_rejects_the_order -v
~~~

Expected: PASS。

- [ ] **Step 5: 写入并读取 skip 历史**

在 service.py 增加真实业务使用的辅助函数：

~~~
def _forward_skipped_nodes(from_node: int, to_node: int) -> list[int]:
    if to_node <= from_node:
        return []
    return [node_id for node_id in sorted(NODES) if from_node < node_id < to_node]

def _record_skipped_nodes(db, order_id, from_node, to_node, operator_id):
    for skipped_node in _forward_skipped_nodes(from_node, to_node):
        db.add(OrderHistory(
            order_id=order_id, from_node=skipped_node, to_node=to_node,
            action="skip", operator_id=operator_id,
            comment=f"从节点{from_node}直接流转至节点{to_node}，跳过此节点",
        ))
~~~

仅在目标级别成功激活后调用，避免目标配置失败时产生假跳过记录。流程查询读取 action == "skip" 的 from_node 集合，节点状态按“当前/驳回 > completed > skipped > pending”优先级计算。

- [ ] **Step 6: 运行跳过测试与完整后端回归**

~~~
python -m unittest tests.test_approval_workflow.ApprovalWorkflowTest.test_approval_defaults_to_first_configured_target_and_records_skipped_nodes -v
python -m unittest discover -s tests -v
~~~

Expected: 新增测试与现有后端测试 PASS；若环境仍缺少 requirements.txt 中的依赖，记录具体导入错误并先完成依赖安装。

- [ ] **Step 7: 更新模型注释并提交后端改动**

~~~
git add backend/app/orders/service.py backend/app/orders/models.py backend/tests/test_approval_workflow.py
git commit -m "fix: correct approval routing defaults and skipped nodes"
~~~

### Task 3: 实现前端默认选择和跳过提示

**Files:**
- Modify: frontend/src/pages/OrderDetailPage.vue。
- Modify: frontend/src/components/ApprovalFlow.vue。
- Test: frontend/src/__tests__/approval-workflow.spec.js。

**Interfaces:**
- Consumes: 后端 ApprovalFlowNode.status = "skipped"、OrderHistory.action = "skip" 和有序目标数组。
- Produces: 实际详情页使用的 defaultTargetId、formatHistoryTitle 导出行为及可识别的 skipped 流程节点。

- [ ] **Step 1: 写前端失败测试**

在 approval workflow spec 中加入：

~~~
import { defaultTargetId, formatHistoryTitle } from '../pages/OrderDetailPage.vue'

it('defaults the approval route to the first configured target', () => {
  expect(defaultTargetId([3, 5])).toBe(3)
  expect(defaultTargetId([])).toBe(null)
})

it('renders skipped workflow nodes and explains skip history', () => {
  const wrapper = mount(ApprovalFlow, {
    props: { nodes: [{ node_id: 2, name: 'Node 2', status: 'skipped', levels: [] }] },
  })
  expect(wrapper.find('.flow-node.skipped').exists()).toBe(true)
  expect(wrapper.text()).toContain('已跳过')
  expect(formatHistoryTitle({
    action: 'skip', from_node: 2, to_node: 4, operator_name: 'Approver',
  })).toContain('已跳过')
})
~~~

- [ ] **Step 2: 运行前端新增测试确认按预期失败**

~~~
npm.cmd test -- --run src/__tests__/approval-workflow.spec.js
~~~

Expected: 失败，因为当前没有 defaultTargetId 导出、没有 skipped 标签/样式、历史标题没有 skip 分支。

- [ ] **Step 3: 实现前端行为**

在普通 script 中导出并实现：

~~~
export function defaultTargetId(targets) {
  return Array.isArray(targets) && targets.length ? targets[0] : null
}
~~~

目标加载后使用 selectedTarget.value = defaultTargetId(targets.value)；驳回默认值改为 prev_node，当前节点为 1 时禁用该选项并切换到可用方案。流程标签增加 skipped: '已跳过'，添加灰色虚线 skipped 样式；formatHistoryTitle 增加 skip 分支，提示从起点直接流转到目标并跳过此节点。

- [ ] **Step 4: 运行前端测试确认通过**

~~~
npm.cmd test -- --run src/__tests__/approval-workflow.spec.js
~~~

Expected: approval workflow frontend tests PASS。

- [ ] **Step 5: 提交前端改动**

~~~
git add frontend/src/pages/OrderDetailPage.vue frontend/src/components/ApprovalFlow.vue frontend/src/__tests__/approval-workflow.spec.js
git commit -m "fix: show default routes and skipped approval nodes"
~~~

### Task 4: 全量验证与交付检查

**Files:**
- Verify: backend/tests/、frontend/src/**/*.spec.js、设计文档和本计划。

**Interfaces:**
- Consumes: Task 2 后端行为和 Task 3 前端展示。
- Produces: 测试证据、变更清单和未解决阻塞项。

- [ ] **Step 1: 运行完整后端测试**

~~~
python -m unittest discover -s tests -v
~~~

Expected: exit code 0，0 failures/errors。

- [ ] **Step 2: 运行完整前端测试**

~~~
npm.cmd test -- --run
~~~

Expected: exit code 0，所有 spec 通过。

- [ ] **Step 3: 检查差异和计划覆盖**

~~~
git diff --check
git status --short
git log -6 --oneline
~~~

确认没有未预期文件、没有空白错误，并逐项对照设计文档的驳回、默认目标、跳过状态、错误处理和测试验收要求。

- [ ] **Step 4: 只基于本轮完整输出报告结果**

只有重新读取上述完整命令输出并确认 exit code 为 0 后，才能报告“修复完成/测试通过”；如果依赖或沙箱仍阻止测试，必须报告具体命令、错误和已验证范围。
