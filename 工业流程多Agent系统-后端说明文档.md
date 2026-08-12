# 工业流程多Agent系统 - 后端说明文档

## 1. 当前架构

后端是 FastAPI + SQLAlchemy Async + Alembic 的异步 API 服务，按业务域拆分为认证、订单、看板、管理配置、工作流和通知模块。工作流主干固定为 6 个大节点，节点间跳转规则可配置；每个大节点内部支持多级审批。

服务入口为 `backend/app/main.py`，统一挂载：

- `/api/auth`：登录、当前用户
- `/api/orders`：订单创建、查询、审批、流转历史、当前审批级别
- `/api/dashboard`：看板统计、节点分布、平均耗时、SSE 摘要推送
- `/api/admin`：用户管理、节点跳转规则、节点内多级审批配置

## 2. 技术栈

- Web 框架：FastAPI
- ORM/迁移：SQLAlchemy Async、Alembic
- 数据库：MySQL 8，代码中部分统计条件兼容 SQLite
- 缓存/队列基础：Redis
- 认证：JWT + bcrypt 密码校验
- 工作流：LangGraph 定义 6 节点骨架，实际审批流转由订单服务层根据配置落库
- 通知：`notification_outbox` 出站表 + 企业微信通知处理模块

## 3. 核心业务模型

### 3.1 固定流程节点

`app/workflow/graph.py` 定义 6 个大节点：

1. 订单录入与初审
2. 技术评审 / 工艺设计
3. 生产排期
4. 生产执行
5. 质检验收
6. 尾款结清

节点之间的允许跳转保存在 `node_transitions`，由 Admin 在流程配置中维护。

### 3.2 多级审批

多级审批是当前唯一生效的审批配置来源：

- `node_approval_levels`：节点内级别，包含 `node_id`、`level_order`、`version`、`approval_mode`、`required_count`、`is_active`
- `level_approvers`：级别审批人，按 `level_id + user_id + version` 绑定
- `order_current_levels`：订单当前所在级别，保存订单进入节点时的 `level_version` 快照
- `level_approval_records`：级别审批动作审计日志

旧的 `node_approvers` 表已在迁移 `005_drop_node_approvers.py` 中删除。用户管理页不再直接配置“节点审批人”，审批权限统一从 `level_approvers` 派生。

### 3.3 节点级版本

版本号是“大节点级”的发布版本，不是单个小级别的独立版本。每次新增、删除、编辑、重排或回滚某节点的级别配置时，系统会：

1. 将该节点当前 active 级别置为历史版本。
2. 以同一个新 `version` 重建该节点所有 active 级别。
3. 保留旧版本用于历史查看和回滚。

运行中的订单使用 `order_current_levels.level_version` 固定在进入节点时的版本；跨到新节点时再读取目标节点最新 active 版本。

## 4. 权限规则

用户角色保存在 `users.role`：

- `admin`：可查看全部订单，可维护用户、跳转规则和多级审批配置；不能审批，也不能查看录入历史
- `approver`：只看到自己负责节点或自己曾审批过的订单；只能审批当前级别中绑定自己的订单
- `viewer`：可查看看板、全部订单、录入历史和审批历史；可被配置为审批人并按绑定级别审批

具备 `can_create_orders` 的普通用户可创建订单，并可查看自己录入历史；观察者可查看全部录入历史。录入人不能审批自己创建的订单。

对于询案发起，创建服务会在落库前校验客户下单节点第一审批层：必须存在足够数量的有效非发起人审批人，人数不少于该层的 `required_count`。这项校验避免“发起人是唯一审批人，但又被禁止自审”导致订单进入大节点后无法继续审批。历史页 `GET /api/orders/entry-history` 始终返回 `EntryHistoryResponse` 分页对象；空数据是正常响应，不应返回空值。

订单列表的范围过滤由 `orders/service.py` 的 `_apply_user_filter()` 和 `_get_user_approver_node_ids()` 实现。审批权限由 `can_approve()` 校验。

## 5. 订单流转

订单创建后进入节点 1，并激活节点 1 的第一个 active 级别。审批入口为：

`POST /api/orders/{order_id}/approve`

通过时：

- 顺序模式：1 人通过即完成该级别
- 并行模式：`approved_count >= required_count` 后完成该级别
- 若当前节点还有下一级，订单停留在同一大节点并切到下一小级别
- 若当前节点所有级别完成，按 `node_transitions` 和 `target_node_id` 进入下一大节点
- 最终节点完成后订单状态为 `completed`，并删除当前级别记录

驳回时支持三种目标：

- `current_node_start`：回到当前大节点第一级
- `prev_level`：回到同一大节点上一级
- `prev_node`：回到上一大节点第一级

所有审批动作写入 `approvals`、`order_history` 和 `level_approval_records`。

## 6. 主要 API

### 6.1 认证

- `POST /api/auth/login`：账号密码登录，返回 JWT
- `GET /api/auth/me`：获取当前登录用户

### 6.2 订单

- `POST /api/orders`：创建订单
- `GET /api/orders`：分页查询订单，支持 `status`、`node`、`search`、`filter_type`、`my_approvals`、`my_nodes_only`
- `GET /api/orders/{id}`：订单详情，返回 `can_user_approve`
- `POST /api/orders/{id}/approve`：审批或驳回
- `GET /api/orders/{id}/level`：订单当前多级审批状态
- `GET /api/orders/{id}/history`：订单流转历史
- `GET /api/orders/{id}/targets`：当前节点可跳转目标
- `GET /api/orders/entry-history`：录入历史；普通用户仅返回本人记录，观察者返回全部记录，管理员拒绝访问
- `GET /api/orders/approvals/my`：当前用户分页审批历史，包含节点和多级审批级别

`filter_type` 与看板卡片对齐：`today_new`、`in_progress`、`abnormal`、`week_completed`、`month_completed`。

### 6.3 管理配置

- `GET /api/admin/users`：用户列表，审批节点信息从 active 多级配置聚合
- `PUT /api/admin/users/{id}`：更新角色和启用状态，忽略旧的审批节点写入
- `POST /api/admin/users/sync`：企业微信通讯录同步占位
- `GET /api/admin/config/transitions`：跳转规则列表
- `POST /api/admin/config/transitions`：新增跳转规则
- `DELETE /api/admin/config/transitions/{id}`：删除跳转规则
- `GET /api/admin/config/node-tree?include_history=true`：节点多级配置树
- `POST /api/admin/config/nodes/{node_id}/edit`：以节点为单位一次性发布级别配置
- `GET /api/admin/config/nodes/{node_id}/history`：节点级版本历史
- `POST /api/admin/config/nodes/{node_id}/revert`：节点级版本回滚

仍保留的单级别接口用于兼容或局部操作，但当前前端主流程优先使用节点级编辑。

### 6.4 看板

- `GET /api/dashboard/overview`：看板聚合数据，包括摘要、状态分布、节点待办、订单趋势、风险订单、最近动态和节点平均耗时；平均耗时固定返回 6 个节点，缺少数据的节点为 0
- `GET /api/dashboard/summary`：今日新增、进行中、待审批、异常、本周完成、本月完成
- `GET /api/dashboard/node-distribution`：固定返回 6 个节点的订单分布，无订单节点补 0
- `GET /api/dashboard/avg-time`：各节点平均耗时，固定返回 6 个节点，缺少数据的节点为 0
- `GET /api/dashboard/risk-orders?page=1&page_size=10`：交付风险订单分页，单页最多 10 条
- `GET /api/dashboard/recent-activity?page=1&page_size=10`：最近订单动态分页，单页最多 10 条
- `GET /api/dashboard/sse/stream`：每 10 秒推送 summary

`/api/dashboard/sse/stream` 接受查询参数 `token`，用于浏览器 EventSource 的鉴权，并每 10 秒推送摘要。

## 7. 部署与开发

`docker-compose.yml` 包含 MySQL、Redis、Backend、Frontend、Adminer。

- 后端端口：`8001`
- 前端开发端口：`3000`
- Adminer：`8080`
- 后端默认挂载 `./backend/app:/app/app`，`DEV=1` 时启用 `uvicorn --reload`
- 前端使用 `Dockerfile.dev` 启动 Vite dev server，挂载 `./frontend:/app` 支持 HMR

常用命令：

```bash
docker compose up -d --build
docker exec damo-backend alembic upgrade head
```

修改 Python/Vue 源码通常无需重建；修改依赖、Dockerfile 或 compose 配置后需要重新构建。

## 8. 目录结构

```text
backend/
  app/
    auth/            # 用户、JWT、权限中间件
    orders/          # 订单模型、接口、筛选与审批核心逻辑
    workflow/        # 6 节点定义、多级审批模型、状态
    admin/           # 用户、跳转规则、多级配置与版本发布 API
    dashboard/       # 看板聚合查询、导出与 SSE
    notifications/   # 企业微信通知、超时提醒、出站队列
    db/              # AsyncSession 与 Alembic 迁移
    main.py          # FastAPI 入口
```

## 9. 注意事项

- `node_approvers` 已废弃并删除，不应再恢复为配置入口。
- 多级审批配置必须通过节点级发布保证同一节点 active 级别版本一致。
- 运行中订单依赖 `level_version` 快照，修改配置不应强行影响已进入该节点的订单。
- 删除或重排级别时要防止破坏正在该级别或该节点审批中的订单。
- 企业微信通知应从 active 的 `level_approvers` 聚合接收人。
