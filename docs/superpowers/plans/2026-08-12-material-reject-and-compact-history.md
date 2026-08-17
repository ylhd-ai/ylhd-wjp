# 资料驳回与简化流转历史 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 支持资料小节点退回上一资料节点，并以大节点聚合展示流转历史。

**Architecture:** 后端从阶段定义逆向查找同一大节点的上一资料阶段，写入独立 `stage_reject` 历史。前端调用新接口，并将原始历史按节点聚合为主线与节点内记录。

**Tech Stack:** FastAPI、SQLAlchemy Async、Vue 3、Naive UI、Vitest、unittest。

## Global Constraints

- 资料驳回仅限当前资料处理人，原因必填，只能退回同一大节点上一资料节点。
- 不修改大节点审批的驳回规则。
- 使用测试驱动，先观察新增测试失败。

---

### Task 1: 资料驳回服务与接口

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Test: `backend/tests/test_inquiry_workflow.py`

- [ ] 添加驳回成功、权限、首个资料节点和空原因的失败测试。
- [ ] 运行指定测试，确认因接口/服务缺失而失败。
- [ ] 实现 `reject_inquiry_stage(db, order, user, comment)` 与 `POST /{order_id}/reject-stage`。
- [ ] 运行指定测试，确认通过。

### Task 2: 聚合历史和操作界面

**Files:**
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] 添加按大节点聚合历史与资料驳回入口的失败测试。
- [ ] 运行指定前端测试，确认失败。
- [ ] 实现聚合函数、折叠时间线及驳回原因弹窗。
- [ ] 运行指定前端测试，确认通过。

### Task 3: 回归与部署

**Files:**
- Modify: `README.md`
- Modify: `工业流程多Agent系统-前端说明文档.md`
- Modify: `工业流程多Agent系统-后端说明文档.md`

- [ ] 同步接口、权限和展示规则。
- [ ] 运行后端全量测试、前端全量测试和生产构建。
- [ ] 重建 backend/frontend 容器并检查 `/api/health`。
