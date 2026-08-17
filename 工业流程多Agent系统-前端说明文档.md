# 工业智能审批系统：前端说明

## 1. 技术与入口

前端使用 Vue 3、Vite、Pinia、Vue Router、Axios、Naive UI 和 ECharts。生产构建由 Nginx 提供，用户从 `http://10.0.1.181/dashboard` 访问；所有业务请求使用同源 `/api`。

`frontend/nginx.conf` 代理三个路径：

- `/api/` 到 backend；
- `/onlyoffice/` 到 OnlyOffice Document Server；
- `/cache/` 到 OnlyOffice，确保编辑器的 `Editor.bin` 等文件不会被 SPA 回退为 HTML。

Nginx 同时设置 `client_max_body_size 20m`，与后端单附件限制保持一致；超过限制的请求不会被默认 1 MB 代理限制提前拦截。

## 2. 路由与导航

| 路由 | 页面 | 访问规则 |
|---|---|---|
| `/dashboard` | 数据全览 | 已登录用户 |
| `/orders` | 订单管理 | 已登录用户 |
| `/orders/create` | 询案发起 | `can_create_orders=true` |
| `/orders/entry-history` | 询案发起历史 | 非管理员；观察者或具备发起权限的用户 |
| `/orders/:id` | 订单详情 | 由后端订单范围校验 |
| `/approval` | 我的审批 | 审批人、观察者 |
| `/approval-history` | 审批历史 | 审批人、观察者 |
| `/users` | 用户管理 | 管理员 |
| `/workflow-config` | 流程配置 | 管理员 |

路由守卫负责登录、管理员和发起权限入口控制；订单详情、附件、审批和历史等真实权限必须以后端返回及后端校验为准。

## 3. 关键页面

### 3.1 询案发起

`OrderCreatePage.vue` 仅收集客户名称、询案号和至少一个附件。附件最大 10 个，前端限制格式为 `.xls`、`.xlsx`、`.pdf`、`.docx`、`.png`、`.jpg`、`.jpeg`、`.zip`。提交 `POST /api/orders/inquiries` 成功后跳转订单详情。

### 3.2 我的审批

`ApprovalPage.vue` 调用 `GET /api/orders/tasks/my`，以两种标签显示：

- 资料待办：当前资料小节点的处理人，按钮为“处理资料”；
- 审批待办：当前审批阶段、当前审批层的审批人，按钮为“处理审批”。资料小节点即使有历史遗留层记录也不会显示为审批待办。

“补充立项单”待办会明确提示需要填写立项号。

### 3.3 订单详情

`OrderDetailPage.vue` 展示询案号、客户、立项号、当前节点和状态，并包含：

- 当前资料待办提示、“资料完成并流转”按钮，以及符合条件时的“驳回资料”按钮；资料驳回弹窗要求填写原因，且仅能退回同一大节点的上一资料步骤；
- 14 步连续流转条，区分资料节点与审批节点；
- 附件上传、下载、删除和 Excel 在线编辑；
- 六个大节点审批流、多轮审批明细和当前节点默认选中规则；
- 简洁流转概览与按大节点聚合的可折叠历史：主时间线仅显示“询案录入”和大节点，展开后分别显示资料步骤（完成/驳回）与审批记录；
- 通过、驳回与最后一级的下一大节点确认弹窗；
- 返回来源页面的按钮。

附件列表仅展示原始文件名；同名新上传由后端拒绝。附件的“在线编辑”对 `.xls/.xlsx` 且后端返回 `can_edit=true` 的文件显示，保存后覆盖原文件。编辑器弹窗加载 OnlyOffice 脚本；初始化失败时展示可重试错误，不显示空白弹窗。关闭编辑器后，页面通过 `getInquiryEditorSessions()` 最多等待 30 秒确认 OnlyOffice 回调保存；等待期间会显示保存提示并禁用“资料完成并流转”，避免文件版本改变时仍打开旧编辑器。

审批按钮仅在 `can_user_approve=true`、订单为 `pending` 且当前会话尚未完成操作时显示。该字段为 `false` 常见原因是：当前节点仍是资料小节点、当前用户不属于当前层级、已在该轮次处理、是询案发起人或订单不在审批中。

### 3.4 询案发起历史与审批历史

`EntryHistoryPage.vue` 支持按询案号/客户、状态和时间范围筛选，分页大小可选 10、20、50。接口返回空列表属于正常结果。

`ApprovalHistoryPage.vue` 展示当前用户参与的审批记录。观察者保留查看入口；普通审批人只看到自己参与的记录。

### 3.5 数据全览

`DashboardPage.vue` 读取聚合接口并在异常时回退至分项接口。页面每 30 秒刷新一次，并通过 SSE 每 10 秒更新汇总数据。风险订单和最近订单动态远程分页，每页 10 条；最近动态文案固定提示仅保留 7 天。

### 3.6 流程配置

`WorkflowConfigPage.vue` 供管理员维护：

- 非审批资料节点的处理人；
- 大节点间跳转规则；
- 每个大节点的审批层级、审批模式、并行通过人数和审批人；
- 节点级发布版本、历史版本和回滚。

“编辑节点”会原子提交一个大节点的完整审批层配置并发布新版本。用户管理页面不维护节点审批人。

## 4. 前端 API 封装

`src/api/orders.js` 的主要调用包括：

- 询案：`createInquiry`、`entryHistory`、`getOrder`、`getOrderHistory`；
- 待办和审批：`myWorkflowTasks`、`approveOrder`、`getOrderLevel`、`getApprovalFlow`、`getApprovalNodeDetail`、`getAllowedTargets`；
- 附件和资料流转：`listInquiryFiles`、`uploadInquiryFiles`、`downloadInquiryFile`、`deleteInquiryFile`、`getInquiryEditorConfig`、`getInquiryEditorSessions`、`completeInquiryStage`、`rejectInquiryStage`、`updateProjectNo`。

## 5. 开发与验证

前端镜像使用 Node 20 构建，再由 Nginx 运行。改动前端生产代码后执行：

```powershell
cd frontend
npm.cmd run test
npm.cmd run build
cd ..
docker compose up -d --build frontend
```

浏览器仍显示旧页面时，先确认访问的是 `http://10.0.1.181`，再强制刷新；不要将 OnlyOffice 的 `/cache/` 请求误判为前端静态资源。
