# 立项号填写入口 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在“补充立项单”节点增加立项号填写和保存入口，并让订单详情头显示已保存立项号。

**Architecture:** 复用现有 `orders.project_no` 字段、`PUT /api/orders/{id}/project-no` 接口和订单详情响应。后端继续执行当前节点、处理人和非空校验；前端只在 `project_form_supplement` 节点显示编辑控件，保存成功后重新加载详情。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Vue 3 Composition API、Naive UI、unittest、Vitest、Vite。

## Global Constraints

- 一个用户任务完成前不创建阶段性提交；代码、测试、迁移和相关文档一次提交。
- 不新增数据库字段或迁移，复用已有 `orders.project_no`。
- 权限校验必须在后端完成，不能只依赖前端隐藏按钮。
- 前端 API 请求集中在 `frontend/src/api/`；页面处理加载、成功和失败状态。

---

### Task 1: 后端立项号更新行为测试

**Files:**
- Modify: `backend/tests/test_inquiry_workflow.py`
- Inspect: `backend/app/orders/service.py`, `backend/app/orders/routes.py`

**Interfaces:**
- Consumes: `service.update_project_no(db, order, user, project_no)`。
- Produces: 对保存成功、空值和无权限场景的回归保护。

- [ ] **Step 1: 增加失败测试**

在现有立项号测试中增加空值和非当前节点处理人场景，断言分别抛出 `ValueError("立项号不能为空")` 和权限异常；成功测试断言 `order.project_no` 被保存。

- [ ] **Step 2: 运行测试确认测试先失败**

运行：`$py -m unittest backend.tests.test_inquiry_workflow -v`

预期：新增断言在当前实现缺少对应校验时失败；若已有校验已满足，则保留测试作为回归测试并进入页面实现。

### Task 2: 立项节点前端填写入口

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Inspect: `frontend/src/api/orders.js`
- Test: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- Consumes: `updateProjectNo(id, projectNo)`、订单详情中的 `current_stage_code`、`can_complete_stage` 和 `project_no`。
- Produces: 仅在 `project_form_supplement` 节点显示立项号输入和保存按钮；保存后调用接口并重新加载详情。

- [ ] **Step 1: 增加失败测试**

在 `inquiry-editor.spec.js` 增加源码断言：页面包含 `project_form_supplement`、`updateProjectNo`、立项号输入绑定和保存文案。

- [ ] **Step 2: 运行前端测试确认失败**

运行：`npm.cmd test -- --run src/__tests__/inquiry-editor.spec.js`

预期：因详情页当前没有编辑入口而失败。

- [ ] **Step 3: 实现最小交互**

增加 `projectNoDraft` 和 `projectNoSaving` 状态；在当前节点为 `project_form_supplement` 且用户可处理时渲染 `n-input` 与保存按钮。保存时调用 `updateProjectNo(props.id, projectNoDraft.value)`，成功后提示并执行现有 `load()`；空值在前端先提示，后端仍做最终校验。

- [ ] **Step 4: 验证前端测试和构建**

运行：`npm.cmd test -- --run src/__tests__/inquiry-editor.spec.js`；然后运行 `npm.cmd run build`。

预期：测试通过，Vite 构建成功。

### Task 3: 联调、文档和一次性提交

**Files:**
- Include: `docs/superpowers/specs/2026-09-21-project-no-input-design.md`
- Include: `docs/superpowers/plans/2026-09-21-project-no-input.md`
- Modify only current-task files from Tasks 1-2.

- [ ] **Step 1: 执行后端相关测试**

运行：`$py -m unittest backend.tests.test_inquiry_workflow backend.tests.test_order_flow_lifecycle -v`。

- [ ] **Step 2: 执行差异检查**

运行：`git diff --check`，确认没有空白错误，也没有暂存用户已有修改。

- [ ] **Step 3: 验证运行状态**

若前端为生产 Docker 镜像，执行 `docker compose up -d --build frontend backend`；确认 `/api/health` 正常，并用已有测试账号打开订单详情验证保存后详情头显示立项号。

- [ ] **Step 4: 一次性提交**

只暂存本任务代码、测试和方案文档，执行：

```text
git commit -m "新增立项节点立项号填写入口"
```

不推送远端，不暂存工作区中已有的其他修改。
