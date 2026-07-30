# 工业流程多Agent系统 - 前端说明文档

## 1. 当前架构

前端是 Vue 3 + Vite + Naive UI 单页应用，按页面、组件、API 封装和状态管理拆分。所有接口通过 `src/api/index.js` 的 Axios 实例访问 `/api`，JWT 存在 `localStorage.token`，请求拦截器自动携带 `Authorization: Bearer <token>`。

核心页面挂在 `Layout.vue` 下：

- `/dashboard`：数据全览
- `/orders`：订单列表
- `/orders/:id`：订单详情与审批
- `/approval`：我的审批
- `/approval-history`：审批历史
- `/users`：用户管理
- `/workflow-config`：流程配置

## 2. 技术栈

- 框架：Vue 3 Composition API
- 构建：Vite
- UI：Naive UI
- 状态：Pinia
- 路由：Vue Router
- HTTP：Axios
- 图表：ECharts
- 测试：Vitest + Vue Test Utils

## 3. 权限与导航

用户状态在 `src/stores/user.js`：

- `isAdmin`：`role === 'admin'`
- `isViewer`：`role === 'viewer'`
- `isApprover`：当前实现为 `approver` 或 `viewer`，用于显示审批相关导航；真实审批权限以后端 `can_user_approve` 为准

路由守卫当前只检查登录状态；角色差异主要体现在菜单展示和后端接口权限上。部分路由保留了 `meta.role` 标记，但当前守卫未据此拦截。当前前端菜单规则：

- 所有登录用户：数据全览、订单管理
- Admin / Viewer：用户管理
- Admin：流程配置
- Approver / Viewer：我的审批、审批历史

Viewer 可查看数据，但后端 `can_approve()` 始终返回不可审批。

## 4. 页面说明

### 4.1 登录页

`LoginPage.vue` 调用 `/auth/login`，登录成功后保存 token 并拉取当前用户信息。

### 4.2 数据全览

`DashboardPage.vue` 展示 5 张统计卡片、节点分布柱状图、节点平均耗时折线图。

统计卡片来自 `/dashboard/summary`，并通过 `/dashboard/sse/stream` 每 10 秒实时刷新摘要。点击卡片会在当前页面跳转到 `/orders?filter_type=...`，订单列表按对应条件筛选。

节点分布接口固定返回 6 个节点，无订单节点显示 0。

### 4.3 订单列表

`OrderListPage.vue` 支持：

- 搜索订单号 / 客户
- 按当前节点筛选
- 读取 URL 中的 `filter_type`
- 显示可关闭的看板筛选标签
- 跳转订单详情

`filter_type` 映射在 `src/utils/constants.js`，与后端支持的 `today_new`、`in_progress`、`abnormal`、`week_completed`、`month_completed` 保持一致。

### 4.4 订单详情

`OrderDetailPage.vue` 展示订单基础信息、当前多级审批状态、流转历史和审批操作。

当前级别信息来自 `/orders/{id}/level`，包括级别顺序、名称、模式、状态、已通过人数和 required_count。订单详情页不展示版本号。

审批通过直接提交；驳回会弹出目标选择：

- 重新走当前节点全部级别
- 回到上一审批级别
- 回到上一大节点

按钮是否可用以后端返回的 `can_user_approve` 为准。

### 4.5 流程配置

`WorkflowConfigPage.vue` 是 Admin 专属页面，包含两部分：

- 节点跳转矩阵：维护 `node_transitions`
- 节点内多级审批：维护每个大节点的级别、模式、审批人和版本

当前推荐操作是“编辑节点”：一次性编辑某个大节点的所有级别并统一发布为新版本。页面支持：

- 查看每个节点 active 版本号
- 新增、删除、重排级别
- 配置并行 / 顺序模式
- 配置审批人
- 查看节点级历史版本
- 将整个节点回滚到历史版本并重新发布

版本号只在节点卡片、编辑弹窗和历史弹窗中显示；级别行和订单详情页不展示版本号。

### 4.6 用户管理

`UserManagementPage.vue` 维护用户角色与启用状态。审批节点只读展示，由后端从 active 的 `level_approvers` 聚合得到。

节点审批人不再在用户管理页编辑，应到“流程配置 -> 编辑节点”中设置。

## 5. API 封装

### 5.1 认证

`src/api/auth.js`

- `login(data)`：登录
- `getMe()`：当前用户

### 5.2 订单

`src/api/orders.js`

- `listOrders(params)`
- `getOrder(id)`
- `getOrderLevel(id)`
- `createOrder(data)`
- `approveOrder(id, data)`
- `getOrderHistory(id)`
- `getAllowedTargets(id)`
- `myApprovals(params)`

### 5.3 看板

`src/api/dashboard.js`

- `getSummary()`
- `getNodeDistribution()`
- `getAvgTime()`
- `ssePath()`
- `getTrend()`：前端已封装，但当前后端未实现，页面会容错

### 5.4 管理配置

`src/api/config.js`

- 用户：`getAdminUsers()`、`updateAdminUser()`、`syncUsers()`
- 跳转规则：`getTransitions()`、`addTransition()`、`deleteTransition()`
- 多级审批：`getNodeTree()`、`editNode()`、`getNodeHistory()`、`revertNode()`
- 兼容级别操作：`createNodeLevel()`、`editNodeLevel()`、`deleteNodeLevel()`、`getLevelHistory()`、`revertLevel()`、`addLevelApprovers()`、`removeLevelApprover()`、`reorderNodeLevel()`

## 6. 主要组件

- `Layout.vue`：侧边栏、顶部栏、Naive UI Provider、子路由出口
- `StatsCards.vue`：看板统计卡片，支持点击筛选和趋势小图
- `OrderTable.vue`：订单/用户等列表复用表格
- `ApprovalCard.vue`：审批工作台卡片
- `NodeTransitionsEditor.vue`：节点跳转规则编辑

## 7. 目录结构

```text
frontend/
  src/
    api/          # Axios 实例与业务接口封装
    components/   # 复用组件
    hooks/        # useAuth、useSSE
    pages/        # 业务页面
    router/       # Vue Router 配置
    stores/       # Pinia 用户状态
    utils/        # 时间、节点标签、筛选常量
    main.js
    App.vue
```

## 8. 开发与运行

当前 compose 使用前端开发模式：

- 前端端口：`3000`
- Vite 代理：`/api -> http://backend:8001`
- 挂载 `./frontend:/app`，支持 HMR

常用命令：

```bash
docker compose up -d --build
npm run test
npm run build
```

如果浏览器没有看到最新前端代码，可清理 Vite 缓存后重启前端容器：

```bash
docker exec damo-frontend sh -c "rm -rf /app/node_modules/.vite"
docker compose restart frontend
```

## 9. 注意事项

- 审批权限以后端为准，前端只做展示和交互控制。
- 用户管理不再写入审批节点配置。
- 流程配置优先使用节点级编辑和发布，避免单级别零散修改导致版本理解混乱。
- 订单详情页不展示审批配置版本号。
- `/dashboard/trend` 当前只是前端预留封装，后端未提供时不影响页面主功能。
