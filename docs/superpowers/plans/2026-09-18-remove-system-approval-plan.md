# 移除系统人工审批 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 移除本系统的人工、多级审批能力，仅保留基于流程节点职责的处理与 ERP 外部审核状态同步。

**Architecture:** 后端以 `OrderStageAssignee` 和连续流转配置作为唯一的节点职责来源，删除审批模型、审批路由、审批通知和审批查询。数据库迁移负责安全清除审批专用表和把历史操作映射为普通流转记录；前端删除审批入口与待审批概念，改为“待处理”。

**Tech Stack:** FastAPI、async SQLAlchemy、Alembic、Vue 3、Vitest、Python unittest。

## Global Constraints

- 只移除本系统人工审批；ERP 返回的审核状态、ERP 订单已审核通过节点及其同步触发条件保持不变。
- 普通用户的节点处理权限由后端基于订单范围与 `OrderStageAssignee` 校验，不能只依赖前端隐藏。
- 删除 `approver` 角色及所有审批专用接口、页面、通知、看板字段和测试。
- 数据库变更必须新增可升级、可降级的 Alembic migration，并将已有 `approve`/`reject` 历史转换为普通流转文本。
- 不提交规划文档；本次任务结束后只做一次中文摘要本地提交，不推送远端。

---

### Task 1: 建立审批移除回归测试与迁移

**Files:**
- Create: `backend/tests/test_approval_removal.py`
- Create: `backend/app/db/migrations/versions/017_remove_system_approval.py`
- Modify: `backend/app/db/migrations/env.py`
- Modify: `backend/app/orders/models.py`
- Modify: `backend/app/workflow/level_models.py`

- [x] 编写会失败的测试：迁移后不再注册 `approvals`、`node_approval_levels`、`level_approvers`、`order_current_levels`、`level_approval_records`；订单历史中的 `approve`/`reject` 被规范化为节点处理/节点退回文本。
- [x] 运行该测试，确认因旧审批模型和迁移缺失而失败。
- [x] 删除审批 ORM 模型与元数据导入，新增 migration：先更新 `order_history.action`，再按外键依赖顺序删除审批表；降级时重建原结构，不恢复已删除的审批明细。
- [x] 重新运行测试并验证 Alembic `upgrade head` 可执行。

### Task 2: 删除后端审批权限、接口、查询与通知

**Files:**
- Modify: `backend/app/auth/middleware.py`
- Modify: `backend/app/auth/models.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/filters.py`
- Modify: `backend/app/admin/routes.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `backend/app/dashboard/queries.py`
- Modify: `backend/app/dashboard/schemas.py`
- Modify: `backend/app/dashboard/export.py`
- Modify: `backend/app/notifications/outbox.py`
- Modify: `backend/app/notifications/templates.py`
- Modify: `backend/app/notifications/timeout.py`
- Modify: `backend/app/workflow/graph.py`
- Modify: `backend/app/workflow/reminder_service.py`
- Modify: `backend/scripts/reset_demo_orders_and_users.py`
- Modify: `backend/tests/test_approval_workflow.py`
- Modify: `backend/tests/test_dashboard.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`

- [x] 编写会失败的接口测试：旧审批路径返回 404；`approver` 不再是有效角色；订单列表只有“待处理/我的节点”筛选，不接受 `pending_approval` 或 `my_approvals`；节点处理通知不调用审批模板。
- [x] 运行该测试，确认其因旧路由、角色和查询存在而失败。
- [x] 移除 `require_approver`、审批数据查询、审批服务函数、审批 schema、管理端多级审批配置和审批通知/超时逻辑。
- [x] 将仪表盘字段改为 `pending_tasks`，查询 `OrderStageAssignee` 与当前阶段职责；保留订单流转、退回、暂停、恢复、跳过及 ERP 刷新逻辑。
- [x] 将演示用户角色统一迁移为 `admin` 或 `user`，并将遗留 `approver` 数据改为 `user`。
- [x] 重新运行后端相关测试，确认旧审批接口不可达、节点职责和 ERP 状态流程正常。

### Task 3: 删除前端审批入口并统一为节点处理

**Files:**
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/pages/OrderListPage.vue`
- Modify: `frontend/src/pages/UserManagementPage.vue`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/stores/user.js`
- Modify: `frontend/src/utils/constants.js`
- Delete: `frontend/src/pages/ApprovalHistoryPage.vue`（如存在）
- Delete: `frontend/src/__tests__/approval-workflow.spec.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/__tests__/dashboard-overview.spec.js`
- Modify: `frontend/src/__tests__/order-navigation.spec.js`
- Modify: `frontend/src/__tests__/orders.spec.js`

- [x] 编写会失败的 Vitest：路由和布局不再含“我的审批/审批历史”；看板显示“待处理”；角色选项不再有 `approver`；订单详情不请求审批流接口。
- [x] 运行目标 Vitest，确认因旧入口和旧字段仍存在而失败。
- [x] 删除审批页面、菜单、按钮、API 调用和审批状态文案，改用节点处理、流转记录和当前处理人提示。
- [x] 保留 ERP 表格中的“审批状态”字段，因为它来自金蝶；保留“ERP 订单已审核通过”作为 ERP 状态节点。
- [x] 重新运行目标 Vitest 并执行前端生产构建。

### Task 4: 全量验证、迁移演练与交付

**Files:**
- Modify: `AGENTS.md`
- Modify: `docs/superpowers/specs/2026-09-18-access-control-and-erp-remediation-design.md`
- Modify: `docs/superpowers/plans/2026-09-18-remove-system-approval-plan.md`

- [x] 复查全仓库人工审批关键词，允许的仅限 migration 历史、迁移兼容说明和 ERP 外部审核状态。
- [x] 执行后端完整 unittest、前端完整 Vitest、前端构建、Alembic upgrade/downgrade 演练和 `git diff --check`。
- [ ] 浏览器验证管理员与普通用户均无审批菜单/入口，ERP 审核状态仍可显示。
- [x] 仅暂存本任务的代码、迁移、测试和相关文档，执行一次中文摘要的本地提交。
