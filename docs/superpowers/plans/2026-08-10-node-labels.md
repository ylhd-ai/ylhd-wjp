# 流程节点名称统一 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不改变节点编号、审批配置和内部处理器名称的前提下，将六个用户可见流程节点统一为新的业务名称。

**Architecture:** 保留节点 ID 1–6 与现有 `node_01` 至 `node_06` 的处理器映射。更新前端展示映射、后端流程图标签和通知模板，使订单页面、配置页、用户管理页、流转历史及通知内容一致使用新名称。

**Tech Stack:** Vue 3、Vitest、Python、unittest、Docker Compose。

## Global Constraints

- 节点编号保持 1–6 不变。
- 已有审批配置、订单和流转记录不迁移、不删除。
- 内部文件名、处理器函数名和流程边保持不变。
- 新名称依次为：客户下单、下ERP订单、订单评审、采购订单申请、出货申请、出货财务复核。

---

### Task 1: 锁定新的节点名称映射

**Files:**
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`
- Modify: `backend/tests/test_approval_workflow.py`

- [ ] **Step 1: Write the failing tests**

```js
expect(nodeLabels).toEqual({
  1: '客户下单', 2: '下ERP订单', 3: '订单评审',
  4: '采购订单申请', 5: '出货申请', 6: '出货财务复核',
})
```

```python
self.assertEqual('出货财务复核', NODES[6]['label'])
self.assertIn('出货财务复核', approval_notice('PO-1', 6, '客户', 1)['description'])
```

- [ ] **Step 2: Run tests to verify they fail**

Run `npm.cmd test -- approval-workflow.spec.js` in `frontend/` and the targeted Python unittest from `backend/`.

- [ ] **Step 3: Implement the new display mapping**

Update the frontend shared labels, configuration/user-management local labels, `workflow.graph.NODES` labels, notification labels, and order-service validation text. Do not rename `node_01` through `node_06` or alter graph edges.

- [ ] **Step 4: Run targeted tests to verify they pass**

Run the same commands. Expected: PASS.

### Task 2: Verify, deploy, and commit

**Files:**
- Modify: `frontend/src/utils/constants.js`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Modify: `frontend/src/pages/UserManagementPage.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `backend/app/workflow/graph.py`
- Modify: `backend/app/notifications/templates.py`
- Modify: `backend/app/orders/service.py`

- [ ] **Step 1: Run complete validation**

Run `npm.cmd test`, `npm.cmd run build`, and `python -m unittest discover -s tests -p 'test_*.py'`.

- [ ] **Step 2: Rebuild containers**

Run `docker compose up -d --build` and confirm frontend and backend are running.

- [ ] **Step 3: Commit**

```bash
git add frontend backend docs/superpowers/plans/2026-08-10-node-labels.md
git commit -m "feat: 统一流程节点名称"
```
