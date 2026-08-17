# 流转历史 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增与审批历史一致的“流转历史”页面，使用户始终能查看本人执行过的资料完成和资料驳回操作。

**Architecture:** 后端从 `OrderHistory` 仅查询当前用户的 `stage_complete`、`stage_reject` 记录，并联表订单和操作人，形成独立的分页响应。前端新增独立页面、菜单和路由；详情页流转后若刷新因权限变为 404，则跳到该页面并提示流转成功。

**Tech Stack:** FastAPI、SQLAlchemy async、Pydantic、Vue 3、Naive UI、Vitest、unittest。

## Global Constraints

- 仅返回当前用户的资料完成和资料驳回记录。
- 流转节点显示操作发生时的 `from_stage_code` 名称，不显示流转箭头。
- 全部对外字段不包含内部订单号。
- 查看详情无权限时显示业务提示，不能显示“订单不存在”。

---

### Task 1: 后端我的流转历史接口

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Test: `backend/tests/test_approval_workflow.py`

- [ ] 编写失败测试：创建同一订单的资料完成、资料驳回和其他用户记录；断言仅当前用户的两类记录返回，包含询案号、立项号、当前操作节点、操作人和时间。
- [ ] 运行后端定向测试，确认接口/服务缺失导致失败。
- [ ] 新增 `TransitionRecord`、`TransitionHistoryResponse` 和 `get_my_transition_history`，以 `OrderHistory.operator_id` 和 `action in ('stage_complete', 'stage_reject')` 查询。
- [ ] 新增 `GET /api/orders/transitions/my`，返回分页记录。
- [ ] 运行定向测试，确认通过。

### Task 2: 审批历史补充询案号

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `frontend/src/pages/ApprovalHistoryPage.vue`
- Test: `backend/tests/test_approval_workflow.py`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] 编写失败测试，断言审批历史记录含询案号且页面将其放在立项号之后。
- [ ] 运行定向测试，确认失败。
- [ ] 在审批历史响应和页面表格增加询案号。
- [ ] 运行定向测试，确认通过。

### Task 3: 流转历史页面与无权限回退

**Files:**
- Create: `frontend/src/pages/TransitionHistoryPage.vue`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/utils/order-navigation.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] 编写失败测试，断言菜单、路由、流转历史字段、资料结果标签及详情回退路径存在。
- [ ] 运行前端定向测试，确认失败。
- [ ] 复用审批历史页面的表格/分页交互，调用新的流转历史接口；流转后 `load()` 出现 404 时跳到流转历史并提示成功。
- [ ] 运行定向测试，确认通过。

### Task 4: 全量验证与部署

**Files:**
- Verify: `backend/tests/`
- Verify: `frontend/src/__tests__/`

- [ ] 运行完整后端测试。
- [ ] 运行完整前端测试与生产构建。
- [ ] 全局扫描对外字段，确认没有引入订单号展示。
- [ ] 重建本地 Docker 前后端并运行健康检查。
