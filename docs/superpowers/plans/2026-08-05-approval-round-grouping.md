# 审批轮次分组展示 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将同一审批节点因驳回重审产生的多条记录按审批轮次分组展示，最近一轮默认展开、历史轮次默认收起。

**Architecture:** 后端以订单历史中“进入目标节点”的事件为轮次边界，将每个层级的 `LevelApprovalRecord` 分配到对应时间窗口，并在节点详情响应中返回 `rounds`。前端以轮次为可折叠容器显示层级、意见和处理时间。

**Tech Stack:** FastAPI、SQLAlchemy async、Pydantic、Python unittest、Vue 3、Vitest。

## Global Constraints

- 首次录入进入节点、跨节点流转进入节点、驳回返回节点均开启新的审批轮次。
- 每轮仅显示该时间窗口内的层级审批记录；保留完整审计历史，不删除数据库记录。
- 最新轮次默认展开，旧轮次默认收起；每条处理记录展示时间。
- 先写失败测试并确认失败，再实现最小代码。

### Task 1: 后端轮次数据

**Files:**
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/service.py`
- Test: `backend/tests/test_approval_workflow.py`

- [ ] 为节点详情增加 `rounds: list[ApprovalFlowRound]`，每轮含 `round_number`、`started_at`、`levels`。
- [ ] 编写两个节点进入事件与四条层级审批记录的失败测试，断言记录被拆分至第 1、2 轮。
- [ ] 以 `submit`、跨节点 `approve`、跨节点 `reject` 的 `to_node` 历史为边界生成轮次；兼容无历史的旧订单。
- [ ] 运行单元测试确认通过。

### Task 2: 前端轮次折叠展示

**Files:**
- Modify: `frontend/src/components/ApprovalLevels.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] 编写失败测试：最近轮次的内容可见，历史轮次内容初始隐藏，点击标题后可展开。
- [ ] 改造 `ApprovalLevels` 接收 `rounds`，默认展开最后一轮，显示轮次标题、状态、层级记录和格式化时间。
- [ ] 订单详情页改为传递节点详情的 `rounds`。
- [ ] 运行前端组件测试确认通过。

### Task 3: 交付验证

**Files:**
- Verify: 后端测试、前端测试、生产构建和容器。

- [ ] 运行完整后端测试、前端测试与前端构建。
- [ ] 重建 `damo-backend`、`damo-frontend` 容器。
- [ ] 检查生产接口响应含轮次数据，并在浏览器可用时执行页面验证。
