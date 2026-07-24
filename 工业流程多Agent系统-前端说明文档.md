# 工业流程多Agent系统 —— 前端说明文档

> 本文档为「工业流程多Agent系统-初步试用方案」的前端部分提取，供前端开发人员参考。
> 原始文档版本: v1.2 | 编制日期: 2026-07-20

---

## 1. 项目概述

### 1.1 目标

构建一套基于多 Agent 架构的工业流程管理系统，覆盖从订单输入到尾款结清的完整链路，支持人工审批、流程跳转、企业微信通知和全链路数据监控。

### 1.2 核心需求

| 编号 | 需求 | 说明 |
|---|---|---|
| R1 | 六节点流程引擎 | 从订单输入到尾款结清共 6 个节点，每节点为独立子 Agent 系统 |
| R2 | 多角色人工审批 | 不同节点由不同用户审批，支持指定跳转到任意下游节点 |
| R3 | 企业微信集成 | 局域网环境，通过企业微信自建应用向个人推送审批通知和超时提醒 |
| R4 | 数据全览 | 实时 Dashboard 观察所有订单运行状态 |
| R5 | 长期归档 | 订单数据、审批记录持久化存储，定期导出归档 |
| R6 | 局域网部署 | 整套系统在局域网内运行，不依赖公网服务 |

### 1.3 6 个流程节点

```
[1] 订单录入与初审 -> [2] 技术评审/工艺设计 -> [3] 生产排期 -> [4] 生产执行 -> [5] 质检验收 -> [6] 尾款结清
```

---

## 2. 技术选型（前端）

| 层次 | 技术 | 理由 |
|---|---|---|
| 框架 | Vue 3（Composition API） | 组合式 API + 类型安全，适合数据密集型后台界面 |
| UI 组件库 | Naive UI | 组件库完善，对表格/表单/图表场景支持良好 |
| 构建工具 | Vite | 快速开发服务器 + 构建 |
| 图表 | ECharts（通过 Naive UI 或直接集成） | Dashboard 柱状图、折线图 |
| HTTP 客户端 | Axios | 请求拦截器统一注入 JWT |
| 状态管理 | Pinia（按需） | 用户信息、全局设置等跨页面共享状态 |
| 路由 | Vue Router 4 | SPA 路由 |

---

## 3. 角色与页面权限

### 3.1 角色体系

| 角色 | 权限 | 界面 |
|---|---|---|
| admin | 全览所有订单、配置节点跳转规则、分配审批人、管理用户 | 管理后台视图 |
| approver | 审批自己负责节点的订单、查看个人审批历史 | 审批工作台 |
| viewer | 只读查看全览 Dashboard，不能操作 | 数据看板（只读） |

### 3.2 页面权限矩阵

| 页面 | admin | approver | viewer |
|---|---|---|---|
| 数据全览 (Dashboard) | 全部数据 | 仅本人负责节点数据 | 只读全部摘要 |
| 订单管理 | 全部订单 | 仅本人负责节点的订单 | 只读列表 |
| 订单详情 | 查看 + 手动干预 | 查看 + 审批操作 | 只读 |
| 审批历史 | 全部 | 本人 | 只读 |
| 用户管理 | 增删改 | - | - |
| 流程配置 | 跳转规则 + 审批人绑定 | - | - |

### 3.3 JWT Token 结构

前端登录后解析 JWT，token 中携带:

```json
{
  "user_id": 1,
  "wecom_userid": "LiGong",
  "role": "approver",
  "approver_node_ids": [2, 4],
  "exp": 1690000000
}
```

前端根据 `role` 和 `approver_node_ids` 控制:
- 侧边栏菜单项的显隐
- 页面内操作按钮的显隐（如"审批"按钮仅 approver 可见且仅对本人负责节点的订单可用）
- 列表数据的本地兜底过滤（后端已过滤，前端做二次保障）

---

## 4. 页面设计

### 4.1 登录页

简洁的单表单页面，企微 UserID + 密码登录。

```
+--------------------------------------------------+
|                                                  |
|         工业流程管理系统                            |
|                                                  |
|         +----------------------------------+     |
|         |  企业微信 UserID  [____________]  |     |
|         |  密码              [____________]  |     |
|         |                                  |     |
|         |  [        登  录          ]       |     |
|         +----------------------------------+     |
|                                                  |
+--------------------------------------------------+
```

**交互要点:**
- 登录成功后将 JWT 存入 localStorage，跳转到 Dashboard
- 登录失败显示错误提示（用户不存在/密码错误/企微账号已禁用）
- Axios 拦截器: 401 时自动跳回登录页

---

### 4.2 Admin 界面（管理后台）

```
+-- 工业流程管理系统 ----------- [3条消息] [管理员] [退出] --+
| 数据全览 |                                                    |
| 订单管理 |  [今日新增:12] [待审批:8] [进行中:47] [本月完成:146] |
| 用户管理 |                                                    |
| 流程配置 |  实时订单状态                                       |
|         |  [搜索订单号...] [筛选节点 v] [筛选状态 v]          |
|         |                                                    |
|         |  订单号     |客户   |当前节点   |状态   |操作      |
|         |  PO-0042   |A公司  |2 技术评审  |待审批  |详情     |
|         |  PO-0041   |B集团  |4 生产执行  |进行中  |详情     |
|         |  PO-0040   |C工厂  |6 尾款结清  |已完成  |详情     |
|         |  PO-0039   |A公司  |4 生产执行  |待审批  |详情     |
|         |                                                    |
|         |  [节点分布柱状图]       [各节点平均耗时折线图]        |
+---------+----------------------------------------------------+
```

**Admin 独有功能:**
- 用户管理: 添加/删除/分配用户角色和审批节点
- 流程配置: 设置每个节点的可跳转目标列表和审批模式
- 手动干预: 可将任意订单强制跳转到指定节点

#### 4.2.1 流程配置页面（Admin 专属）

管理员在此页面配置每个审批节点可以跳转到哪些下游节点，以及每个节点的审批人分配。无需写 SQL，纯 UI 操作。

```
+-- 工业流程管理系统 --------------- [管理员] --+
|                                               |
|  流程配置                                      |
|                                               |
|  +-- 节点跳转规则 ---------------------------+ |
|  |                                            | |
|  |  选择节点: [v 2 技术评审/工艺设计   ]       | |
|  |                                            | |
|  |  允许跳转至:                                | |
|  |  [x] 3 生产排期                             | |
|  |  [x] 1 订单录入与初审 (驳回)                | |
|  |  [ ] 4 生产执行                             | |
|  |  [ ] 5 质检验收                             | |
|  |  [ ] 6 尾款结清                             | |
|  |                                            | |
|  |  [保存此节点跳转规则]                       | |
|  +--------------------------------------------+ |
|                                               |
|  +-- 当前规则总览（矩阵视图）------------------+ |
|  |                                            | |
|  |          | 1| 2| 3| 4| 5| 6| 终          | |
|  |  1 订单录入|   | X |   |   |   |   |       | |
|  |  2 技术评审| X |   | X |   |   |   |       | |
|  |  3 生产排期|   |   |   | X |   |   |       | |
|  |  4 生产执行|   |   |   |   | X |   |       | |
|  |  5 质检验收|   |   |   | X |   | X |       | |
|  |  6 尾款结清|   |   |   |   |   |   | X     | |
|  |                                            | |
|  |  X = 允许跳转   空 = 不允许                 | |
|  +--------------------------------------------+ |
|                                               |
|  +-- 节点审批人分配 -------------------------+ |
|  |                                            | |
|  |  节点          | 审批人    | 模式          | |
|  |  1 订单录入初审  | 张工      | 任意一人 [v]  | |
|  |  2 技术评审     | 李工,王工  | 任意一人 [v]  | |
|  |  2 技术评审     | [+添加审批人]             | |
|  |  3 生产排期     | 赵工      | 全部通过 [v]  | |
|  |  ...                                       | |
|  |                                            | |
|  |  [+绑定审批人到节点]                        | |
|  +--------------------------------------------+ |
+---------------------------------------------------+
```

**交互逻辑:**
- 跳转规则和审批人绑定均通过 Web 表单操作，点「保存」后调用 `PUT /api/config/transitions` 和 `PUT /api/config/approvers` 写入数据库
- 右侧矩阵视图实时反映所有跳转关系
- 管理员无需知道 SQL 表结构

#### 4.2.2 用户管理页面（Admin 专属）

```
+-- 工业流程管理系统 --------------- [管理员] --+
|                                               |
|  用户管理                                      |
|                                               |
|  [+同步企微用户]  <- 一键从企微通讯录拉取最新用户 |
|                                               |
|  企微UserID | 姓名 | 部门   | 企微状态 | 角色  | 负责节点 | 操作  |
|  ZhangSan  | 张工 | 技术部 | .启用   | approver| 1,2    | 编辑   |
|  LiSi      | 李工 | 生产部 | .启用   | approver| 2,4    | 编辑   |
|  WangWu    | 王总 | 管理层 | .启用   | admin  | 全部   | 编辑   |
|  ZhaoLiu   | 赵六 | -     | .已离职 | viewer  | -      | -     |
|  NewUser   | 新员工| 技术部 | .启用   | viewer  | -      | 编辑   |
|                                               |
+---------------------------------------------------+
```

**交互要点:**
- 「同步企微用户」按钮调用 `POST /api/admin/users/sync`
- 新同步进来的用户默认 `role=viewer`，需 Admin 手动分配角色和审批节点
- 企微状态为「已离职/禁用」的用户行变灰，无法登录但数据保留
- 点击「编辑」弹出模态框修改用户角色和节点分配

---

### 4.3 Approver 界面（审批工作台）

```
+-- 工业流程管理系统 ----------- [5条消息] [李工(审批人)] --+
| 我的审批 |                                                 |
| 审批历史 |  待我审批 (3)                                     |
|         |                                                   |
|         |  +-- PO-0042 -----------------------------------+ |
|         |  |  A公司 . 128000 . 2 技术评审 . 等待 10 分钟    | |
|         |  +----------------------------------------------+ |
|         |  +-- PO-0039 -----------------------------------+ |
|         |  |  B集团 . 56000  . 4 生产执行 . 等待 2 小时    | |
|         |  +----------------------------------------------+ |
|         |  +-- PO-0035 -----------------------------------+ |
|         |  |  C工厂 . 210000 . 4 生产执行 . !!超时 3 小时!! | |
|         |  +----------------------------------------------+ |
+---------+---------------------------------------------------+
```

**审批详情页（点击订单后进入）:**

```
+-- [< 返回]        订单 #PO-0042 审批            --+
|                                                  |
|  +-- 订单信息 ------------------------------------+ |
|  |  订单编号   PO-2026-0042                        | |
|  |  客户       A 公司                              | |
|  |  产品       某种工业零部件 x 500 件              | |
|  |  金额       ￥128,000.00                        | |
|  |  交期       2026-08-15                          | |
|  |  创建时间    2026-07-14 09:30                    | |
|  |  当前节点    2 技术评审/工艺设计                  | |
|  |  当前状态    [待审批]                            | |
|  +------------------------------------------------+ |
|                                                  |
|  +-- 流转历史 (点击展开) -------------------------+ |
|  |  2026-07-14 09:30  [1] 订单录入 -> [2] 技术评审 | |
|  |  操作人: 张三  操作: 提交                        | |
|  |  备注: 客户提供图纸已上传                        | |
|  +------------------------------------------------+ |
|                                                  |
|  +-- 审批操作 ------------------------------------+ |
|  |  审批意见:                                      | |
|  |  +------------------------------------------+  | |
|  |  |                                          |  | |
|  |  +------------------------------------------+  | |
|  |                                                | |
|  |  跳转到: [v 3 生产排期              ]           | |
|  |         (仅显示配置的合法跳转目标)               | |
|  |                                                | |
|  |  [通过并跳转]  [驳回]                           | |
|  +------------------------------------------------+ |
+------------------------------------------------------+
```

**交互要点:**
- 审批卡片列表: 超时的订单卡片以红色边框/背景高亮
- 点击订单卡片进入审批详情页
- 跳转目标下拉框仅显示该节点`node_transitions`配置的合法目标
- 点击「通过并跳转」调用 `POST /api/orders/{id}/approve`
- 乐观锁冲突（409）时弹窗提示"订单已被他人处理，请刷新页面"
- 审批完成后自动返回审批列表

---

### 4.4 Viewer 界面（数据看板）

```
+-- 工业流程管理系统 --------------- [赵总(观察者)] --+
| 数据全览 |                                           |
|         |  [今日新增:12] [待审批:8] [进行中:47] [本月完成:146] |
|         |                                           |
|         |  实时订单状态                               |
|         |  [搜索订单号...] [筛选节点 v] [筛选状态 v]   |
|         |                                           |
|         |  订单号     |客户   |当前节点   |状态       |
|         |  PO-0042   |A公司  |2 技术评审  |待审批     |
|         |  PO-0041   |B集团  |4 生产执行  |进行中     |
|         |  PO-0040   |C工厂  |6 尾款结清  |已完成     |
|         |                                           |
|         |  [节点分布柱状图]   [各节点平均耗时折线图]    |
+---------+-------------------------------------------+
```

**Viewer 限制:**
- 所有操作按钮隐藏（不能进入详情、不能审批）
- 列表仅展示摘要信息
- 图表数据与 admin 一致

---

## 5. 前端组件拆分

### 5.1 页面清单

```
src/
  pages/
    LoginPage.vue              # 登录页
    DashboardPage.vue          # 数据全览（admin/viewer 共用，按角色过滤）
    OrderListPage.vue          # 订单列表（admin/approver 共用，按角色过滤）
    OrderDetailPage.vue        # 订单详情（admin 可手动干预，approver 可审批）
    ApprovalPage.vue           # 审批操作页（approver 专属）
    ApprovalHistoryPage.vue    # 审批历史（approver 专属）
    UserManagementPage.vue     # 用户管理（admin 专属）
    WorkflowConfigPage.vue     # 流程配置（admin 专属）
```

### 5.2 公共组件

| 组件 | 用途 | 复用页面 |
|---|---|---|
| Layout.vue | 带侧边栏的整体布局，根据 role 渲染不同菜单 | 所有内部页面 |
| ApprovalCard.vue | 审批卡片（显示订单摘要 + 等待时间） | ApprovalPage |
| OrderTable.vue | 订单表格（可配置列显隐和操作按钮） | Dashboard、OrderListPage |
| StatsCards.vue | 顶部统计卡片行 | Dashboard |



| NodeTransitionsEditor.vue | 跳转规则的可视化编辑组件（复选框 + 矩阵视图） | WorkflowConfigPage |

### 5.3 组件树

```
App.vue
  |- LoginPage.vue
  |- Layout.vue
       |- Sidebar (根据 role 动态渲染菜单)
       |    admin:    数据全览 / 订单管理 / 用户管理 / 流程配置
       |    approver: 我的审批 / 审批历史
       |    viewer:   数据全览
       |- HeaderBar (消息通知 + 用户信息 + 退出)
       |- RouterView
            |- DashboardPage.vue
            |    |- StatsCards.vue
            |    |- OrderTable.vue
            |    |- ECharts (柱状图 + 折线图)
            |- OrderListPage.vue
            |    |- OrderTable.vue
            |- OrderDetailPage.vue
            |    |- 订单信息面板
            |    |- 流转历史（可展开）
            |    |- 审批操作区（仅 approver）
            |        |- 下拉框（合法跳转目标）
            |        |- 审批意见输入框
            |        |- 通过/驳回按钮
            |- ApprovalPage.vue
            |    |- ApprovalCard.vue (v-for)
            |- ApprovalHistoryPage.vue
            |    |- OrderTable.vue
            |- UserManagementPage.vue (admin)
            |- WorkflowConfigPage.vue (admin)
                 |- NodeTransitionsEditor.vue
                 |- 审批人绑定表单
```

---

## 6. API 调用层设计

### 6.1 Axios 实例配置

```typescript
// src/api/index.ts
import axios from "axios";
import router from "@/router";

const api = axios.create({
  baseURL: "/api",
  timeout: 10000,
});

// 请求拦截器: 自动注入 JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// 响应拦截器: 统一错误处理
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      router.push("/login");
    }
    if (error.response?.status === 409) {
      // 乐观锁冲突: 通知用户刷新
      ElMessage.warning("订单已被他人处理，请刷新页面");
    }
    return Promise.reject(error);
  }
);

export default api;
```

### 6.2 前端调用的 API 端点汇总

| 模块 | 方法 | 路径 | 调用页面 |
|---|---|---|---|
| 认证 | POST | `/api/auth/login` | LoginPage |
| 订单 | GET | `/api/orders` | Dashboard, OrderListPage |
| 订单 | GET | `/api/orders/{id}` | OrderDetailPage |
| 订单 | POST | `/api/orders/{id}/approve` | OrderDetailPage (审批区) |
| 订单 | GET | `/api/orders/{id}/history` | OrderDetailPage (流转历史) |
| 配置 | GET | `/api/config/transitions` | WorkflowConfigPage |
| 配置 | PUT | `/api/config/transitions` | WorkflowConfigPage |
| 配置 | GET | `/api/config/approvers` | WorkflowConfigPage |
| 配置 | PUT | `/api/config/approvers` | WorkflowConfigPage |
| 用户 | GET | `/api/admin/users` | UserManagementPage |
| 用户 | PUT | `/api/admin/users/{id}` | UserManagementPage (编辑弹窗) |
| 用户 | POST | `/api/admin/users/sync` | UserManagementPage |
| 看板 | GET | `/api/dashboard/summary` | DashboardPage |
| 看板 | GET | `/api/dashboard/node-distribution` | DashboardPage (柱状图) |
| 看板 | GET | `/api/dashboard/avg-time` | DashboardPage (折线图) |
| 看板 | GET | `/api/dashboard/sse/stream` | DashboardPage (SSE实时刷新) |

---

## 7. 目录结构（前端）

```
frontend/
  src/
    App.vue                          # 根组件
    main.ts                          # 入口文件
    pages/
      LoginPage.vue                  # 登录页
      DashboardPage.vue              # 数据全览
      OrderListPage.vue              # 订单列表
      OrderDetailPage.vue            # 订单详情（含审批操作）
      ApprovalPage.vue               # 审批工作台（待审批列表）
      ApprovalHistoryPage.vue        # 审批历史
      UserManagementPage.vue         # 用户管理（admin）
      WorkflowConfigPage.vue         # 流程配置（admin）
    components/
      Layout.vue                     # 带侧边栏的整体布局
      ApprovalCard.vue               # 审批卡片
      OrderTable.vue                 # 订单表格
      StatsCards.vue                 # 统计卡片行
      NodeTransitionsEditor.vue      # 跳转规则编辑组件
    hooks/
      useAuth.ts                     # 认证 hook (login/logout/getUser)
      usePermission.ts               # 权限判断 hook (canApprove/isAdmin)
    api/
      index.ts                       # Axios 实例 + 拦截器
      auth.ts                        # 认证 API
      orders.ts                      # 订单 API
      config.ts                      # 配置 API
      users.ts                       # 用户管理 API
      dashboard.ts                   # 数据看板 API
    lib/
      utils.ts                       # 工具函数
      constants.ts                   # 常量（节点名称映射等）
    router/
      index.ts                       # 路由定义 + 导航守卫
    stores/
      user.ts                        # 用户状态（Pinia）
    types/
      index.ts                       # TypeScript 类型定义
  package.json
  vite.config.js
  index.html
```

---

## 8. 路由设计

```typescript
// src/router/index.ts
const routes = [
  { path: "/login", component: LoginPage, meta: { public: true } },
  {
    path: "/",
    component: Layout,
    children: [
      { path: "", redirect: "/dashboard" },
      { path: "dashboard", component: DashboardPage },
      { path: "orders", component: OrderListPage },
      { path: "orders/:id", component: OrderDetailPage, props: true },
      { path: "approval", component: ApprovalPage, meta: { role: "approver" } },
      { path: "approval-history", component: ApprovalHistoryPage, meta: { role: "approver" } },
      { path: "users", component: UserManagementPage, meta: { role: "admin" } },
      { path: "workflow-config", component: WorkflowConfigPage, meta: { role: "admin" } },
    ],
  },
];

// 导航守卫: 未登录跳登录页, 无权限跳 dashboard
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem("token");
  if (!token && !to.meta.public) return next("/login");
  if (token && to.meta.role) {
    const user = parseJwt(token);
    if (user.role !== "admin" && to.meta.role === "admin") return next("/dashboard");
    if (user.role === "viewer" && to.meta.role === "approver") return next("/dashboard");
  }
  next();
});
```

---

## 9. 开发阶段规划（前端）

### 阶段一: 骨架搭建 (1-2 周)
- [✓] Vue 3 项目初始化（Vite + Naive UI + Vue Router + Pinia）
- [✓] 登录页 + JWT 存储 + Axios 拦截器
- [✓] Layout 布局（侧边栏根据角色动态渲染）
- [✓] 路由定义 + 导航守卫

### 阶段二: 核心流程 (2-3 周)
- [✓] 订单列表页（分页、搜索、筛选）
- [✓] 订单详情页 + 审批操作区（跳转目标下拉 + 通过/驳回按钮）
- [✓] 审批工作台（卡片列表 + 超时高亮）
- [✓] 审批历史页

### 阶段三: Admin 专属 (1 周)
- [✓] 流程配置页（NodeTransitionsEditor + 审批人绑定表单）
- [✓] 用户管理页（表格 + 编辑弹窗 + 同步按钮）

### 阶段四: 数据全览 (1 周)
- [✓] Dashboard 统计卡片 + ECharts 图表 + 具体数字信息
- [✓] SSE 实时数据刷新

### 阶段五: 联调与部署 (1 周)
- [ ] 前后端联调
- [ ] `npm run build` 输出静态文件
- [ ] Nginx 部署验证

---

## 10. 风险与注意事项（前端）

| 风险 | 应对 |
|---|---|
| 局域网内 DNS/网络不稳定 | 前端直连服务器 IP（`http://192.168.1.100`），Vite 开发代理配置指向后端 |
| 审批并发冲突 | 处理后端返回 409 状态码，弹窗提示用户刷新 |
| 企微卡片跳转链接 | 卡片中 URL 使用局域网 IP，确保客户端浏览器能访问 |
| 角色权限前后不一致 | 前端路由守卫做 UI 层拦截（兜底），后端中间件 + SQL 过滤做数据层保障 |
| SPA 路由刷新 404 | Nginx 配置 `try_files $uri /index.html` |
| 长时间不操作 token 过期 | Axios 拦截器捕获 401 自动跳转登录页 |
