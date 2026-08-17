# 询案录入资料归并与简洁历史展示 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将客户下单前的资料步骤归入询案录入，并以编号清单展示历史明细。

**Architecture:** 前端历史聚合函数根据资料阶段代码识别客户下单前的操作，并将其加入询案录入条目。模板使用统一的紧凑资料步骤行，显示状态、处理人与时间。

**Tech Stack:** Vue 3、Naive UI、Vitest。

## Global Constraints

- 不修改历史数据或后端接口。
- 保留现有大节点审批记录和资料驳回审计记录。

---

### Task 1: 修正历史归并和展示

**Files:**
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`

- [ ] 为客户下单前资料记录归入询案录入写失败用例。
- [ ] 运行 `npm.cmd test -- --run src/__tests__/approval-workflow.spec.js`，确认用例因错误归并失败。
- [ ] 修改聚合函数和模板为编号、状态、处理人、时间的简洁资料清单。
- [ ] 再次运行该测试确认通过。

### Task 2: 回归验证

**Files:**
- Modify: `README.md`

- [ ] 更新流转历史展示规则说明。
- [ ] 运行 `npm.cmd test` 与 `npm.cmd run build`。
