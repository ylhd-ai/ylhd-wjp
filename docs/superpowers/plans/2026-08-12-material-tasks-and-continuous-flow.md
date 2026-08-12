# 资料待办与连续流转 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让小节点以可处理的资料待办呈现，并在订单详情中连续展示小节点和大审批节点，同时修复 Excel 在线编辑的可诊断加载失败。

**Architecture:** 后端为当前资料节点生成与“大审批待办”并列的待办条目；前端“我的审批”按任务类型区分并跳转到订单详情。订单详情通过统一的连续阶段序列展示当前状态和历史；OnlyOffice 编辑器在脚本、配置或初始化任一阶段失败时展示可重试错误，而非空白弹窗。

**Tech Stack:** FastAPI、SQLAlchemy、Vue 3、Naive UI、OnlyOffice、Vitest、unittest。

## Global Constraints

- 资料节点处理人可上传、在线编辑、保存并完成流转；大节点审批人仍使用通过/驳回。
- OnlyOffice 仅支持 `.xlsx`，保存使用现有强制保存回调。
- 小节点按既定顺序插入客户下单与下 ERP 订单等大节点之间。
- 所有行为变更先写失败测试，再做最小实现。

---

### Task 1: 修复并诊断 OnlyOffice 编辑器

**Files:**
- Modify: `frontend/src/components/InquiryExcelEditor.vue`
- Test: `frontend/src/__tests__/inquiry-editor.spec.js`

- [ ] 为脚本加载、编辑配置和 `DocsAPI` 初始化分别写失败测试。
- [ ] 验证测试在现状下失败。
- [ ] 增加加载状态、明确错误、重试按钮，并只在脚本实际加载完成后初始化编辑器。
- [ ] 验证测试通过，并以生产接口验证编辑配置及文档地址可访问。

### Task 2: 资料待办 API 与列表

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `frontend/src/pages/ApprovalPage.vue`
- Test: `backend/tests/test_inquiry_workflow.py`
- Test: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] 写失败测试：当前资料节点处理人在待办接口中获得 `material` 类型条目，其他用户没有。
- [ ] 实现 `get_my_tasks`，合并资料待办与当前大审批待办。
- [ ] 在“我的审批”以标签、节点说明、到达时间和“处理资料”入口展示资料待办。
- [ ] 验证处理资料后可跳转订单详情。

### Task 3: 连续流转与小节点提示

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Create: `frontend/src/components/ContinuousFlow.vue`
- Test: `frontend/src/__tests__/continuous-flow.spec.js`

- [ ] 写失败测试：阶段序列包含小节点，当前节点有高亮，完成后显示下一节点名称。
- [ ] 实现连续阶段条：客户下单前小节点、大审批节点间资料小节点及后续大节点顺序连续显示。
- [ ] 在当前资料节点显示固定待办提示条，流转成功消息显示“从 A 流转至 B”。
- [ ] 将流转历史按连续阶段及操作时间显示，保留审批级别详情。

### Task 4: 附件操作可见性与最终验证

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/order-detail.spec.js`

- [ ] 写失败测试：Excel 附件有明确的“在线编辑”按钮。
- [ ] 将附件操作改为固定可见按钮组，避免长文件名挤压操作。
- [ ] 运行后端全量测试、前端测试与生产构建。
- [ ] 重建相关容器并用真实角色验证资料待办、编辑器配置、资料流转提示和连续历史。
