# 停用审批界面 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 移除当前系统所有面向用户的审批入口和审批配置，使订单只按资料节点人工完成并流转。

**Architecture:** 以 Vue 前端为主要修改面，删除审批页面、菜单、路由和流程配置中的多级审批 UI；保留后端审批表、历史和兼容接口，避免存量数据损坏。订单详情和看板只保留连续流转语义，原有流转配置与人员配置继续复用。

**Tech Stack:** Vue 3、Vue Router、Naive UI、Vitest、Vite、Docker Compose。

## Global Constraints

- 不删除数据库审批表、审批历史或迁移文件。
- 不接入真实 ERP。
- 资料节点的完成、驳回、暂停、终止和恢复能力必须保留。
- 修改前先写失败测试；前端全量测试和生产构建必须通过。

---

### Task 1: 建立审批入口移除的失败测试

**Files:**
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/__tests__/management-pages.spec.js`

- [ ] **Step 1: 增加断言**

断言 `buildMenuOptions` 对 admin、approver、viewer 都不返回 `/approval` 或 `/approval-history`；断言路由不再注册这两个路径；断言 `WorkflowConfigPage.vue` 不包含 `node-version-card`、`showHistory`、`doRevertNode`、`confirmEditNode`，但仍包含 `pmc-config-card`、`erp-sync-card` 和 `NodeTransitionsEditor`。

- [ ] **Step 2: 运行专项测试确认失败**

运行：`npm.cmd test -- --run src/__tests__/approval-workflow.spec.js src/__tests__/frontend-fixes.spec.js src/__tests__/management-pages.spec.js`

预期：新增断言因旧审批菜单、路由或审批配置仍存在而失败。

### Task 2: 移除流程配置页审批 UI

**Files:**
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`

- [ ] **Step 1: 删除审批模板区域**

删除节点内多级审批卡片、节点编辑弹窗、添加审批人弹窗和历史回滚弹窗，只保留 PMC、资料节点处理人、流程跳转矩阵和 ERP 同步卡片。

- [ ] **Step 2: 删除对应脚本和 API 引用**

删除 `getNodeTree`、`editNode`、`getNodeHistory`、`revertNode` 及其状态、编辑函数、历史函数和回滚函数；保留 `getTransitions`、`getStageAssignees`、`updateStageAssignees` 和资料节点保存逻辑。

- [ ] **Step 3: 清理无用样式和组件导入**

移除只服务于审批弹窗/版本卡片的 Naive UI 组件导入与样式，确保 PMC 和 ERP 卡片布局不变。

### Task 3: 移除审批菜单和路由入口

**Files:**
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] **Step 1: 删除菜单逻辑**

移除 `canReview` 变量及审批菜单判断；保留“流转历史”菜单，因为它记录资料节点流转而不是审批。

- [ ] **Step 2: 删除审批路由**

移除 `/approval` 与 `/approval-history` 路由，旧地址由全局未匹配路由回退到看板；不删除后端兼容接口。

- [ ] **Step 3: 清理页面标题映射**

删除 `pageTitle` 中的审批页面标题。

### Task 4: 检查并清理其他用户可见审批入口

**Files:**
- Inspect/Modify: `frontend/src/pages/OrderDetailPage.vue`
- Inspect/Modify: `frontend/src/pages/DashboardPage.vue`
- Inspect/Modify: `frontend/src/pages/OrderListPage.vue`
- Inspect/Modify: `frontend/src/components/ApprovalCard.vue`
- Inspect/Modify: `frontend/src/components/ApprovalFlow.vue`
- Inspect/Modify: `frontend/src/components/ApprovalLevels.vue`

- [ ] **Step 1: 搜索审批可见入口**

运行 `rg -n "审批|approval|approver" frontend/src`，逐项确认是历史兼容代码、资料流转代码还是用户可见审批入口。

- [ ] **Step 2: 移除用户可操作入口**

删除或替换订单详情、看板、列表中的审批按钮、审批待办和审批卡片；历史数据只保留只读流转记录，不新增审批操作。

- [ ] **Step 3: 运行全量前端测试**

运行：`npm.cmd test`

预期：所有测试通过。

### Task 5: 构建、部署和核对

**Files:**
- No source changes expected.

- [ ] **Step 1: 构建前端**

运行：`npm.cmd run build`

- [ ] **Step 2: 重建前端容器**

运行：`docker compose -f docker-compose.yml up -d --build frontend`

- [ ] **Step 3: 核对运行状态**

运行：`docker compose -f docker-compose.yml ps` 与 `Invoke-WebRequest -UseBasicParsing http://127.0.0.1/`，确认前端容器运行且首页返回 200。

- [ ] **Step 4: 浏览器核对**

以管理员身份打开流程配置，确认页面不再出现审批卡片、审批级别、审批人配置、历史和回滚；以普通业务账号确认侧栏没有审批入口。
