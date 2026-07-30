# 工业流程多Agent系统 - 协作开发说明

## 1. 文档目的

本文用于协助开发人员快速了解、运行和修改当前系统。内容以现有代码为准；前后端详细实现可继续参考：

- `工业流程多Agent系统-前端说明文档.md`
- `工业流程多Agent系统-后端说明文档.md`

## 2. 系统概述

系统用于管理工业订单从录入到尾款结清的流转和审批，固定包含 6 个大节点：

1. 订单录入与初审
2. 技术评审 / 工艺设计
3. 生产排期
4. 生产执行
5. 质检验收
6. 尾款结清

节点之间的可跳转关系由管理员配置。每个节点可包含多个审批级别，支持顺序审批和并行审批。

## 3. 技术架构

```text
浏览器
  -> Vue 3 + Vite + Naive UI（3000）
  -> /api 代理
  -> FastAPI + SQLAlchemy Async（8001）
  -> MySQL 8

后台基础设施：Redis、Alembic、企业微信通知模块
数据库管理：Adminer（8080）
```

前端使用 Pinia 管理登录用户，Axios 统一携带 JWT。后端按 `auth`、`orders`、`dashboard`、`admin`、`workflow`、`notifications` 等业务域组织代码。

## 4. 角色与权限

| 功能 | 管理员 `admin` | 审批人 `approver` | 观察者 `viewer` |
|---|---:|---:|---:|
| 数据全览 | 是 | 是 | 是 |
| 查看订单 | 全部 | 负责或审批过的订单 | 全部，只读 |
| 执行审批 | 是 | 仅当前级别绑定本人时 | 否 |
| 我的审批 / 审批历史 | 菜单不显示 | 是 | 显示，但不可审批 |
| 用户管理 | 是 | 否 | 否 |
| 流程配置 | 是 | 否 | 否 |

权限以服务端校验为准。前端菜单和路由只负责界面隔离，不能代替后端鉴权。

审批人配置的唯一有效来源是 `level_approvers`。旧的 `node_approvers` 已删除，不应恢复或重新接入。

## 5. 系统使用

### 5.1 登录与退出

1. 打开 `http://localhost:3000`。
2. 使用企业微信 UserID 和系统密码登录。
3. JWT 默认有效期为 8 小时；账号冻结、企微停用或令牌失效后需要重新登录。
4. 点击右上角“退出”清除本地登录状态。

### 5.2 数据全览

- 查看今日新增、进行中、异常、本周完成和本月完成数据。
- 查看 6 个节点的订单分布和平均耗时。
- 点击统计卡片可跳转到订单列表，并自动附带对应筛选条件。
- 页面通过 SSE 每 10 秒刷新统计摘要。

### 5.3 订单查询与详情

- 在“订单管理”中按订单号、客户或当前节点筛选。
- 点击“详情”查看订单信息、当前审批级别和流转历史。
- 当前前端没有新建订单表单；创建订单仅提供 `POST /api/orders` 接口。

### 5.4 审批操作

审批人从“我的审批”进入待办订单，或从订单详情进入审批：

- **通过**：完成当前审批动作。顺序模式按配置推进；并行模式达到 `required_count` 后进入下一级。
- **驳回**：必须填写原因，并选择回到当前节点首级、上一级或上一大节点。
- 当前节点全部级别完成后，订单按允许的节点跳转规则继续流转。
- 最后一个节点完成后，订单状态变为 `completed`。

管理员可审批任意当前级别；观察者只能查看，不能提交审批。

### 5.5 用户管理

仅管理员可使用：

- 查看用户、角色、启用状态和负责节点。
- 修改角色和启用状态。
- 负责节点为只读聚合结果，来自当前生效的多级审批配置。
- 审批人应在“流程配置”中维护，不能在用户管理中直接分配。

### 5.6 流程配置

仅管理员可使用：

- 维护节点跳转矩阵。
- 编辑节点内的审批级别、审批模式、通过人数和审批人。
- 新增、删除或调整级别顺序。
- 查看节点历史版本并执行整节点回滚。

每次保存都会把该节点完整配置发布为新版本。同一节点的所有生效级别共享一个版本号。运行中的订单继续使用进入节点时保存的 `level_version` 快照，不受后续配置变更影响；进入新节点时才读取该节点最新版本。

## 6. 核心业务数据

| 表 | 用途 |
|---|---|
| `users` | 用户、角色及启用状态 |
| `orders` | 订单和当前大节点 |
| `order_history` | 节点流转历史 |
| `approvals` | 订单审批记录 |
| `node_transitions` | 大节点跳转规则 |
| `node_approval_levels` | 节点内审批级别及版本 |
| `level_approvers` | 级别审批人 |
| `order_current_levels` | 订单当前级别和版本快照 |
| `level_approval_records` | 多级审批审计记录 |
| `notification_outbox` | 通知出站任务 |

## 7. 代码模块

```text
frontend/src/
  api/          API 封装
  components/   公共组件
  pages/        页面
  router/       路由与角色访问控制
  stores/       用户和登录状态
  hooks/        登录、SSE 等组合逻辑
  utils/        节点、筛选和时间工具

backend/app/
  auth/          登录、JWT、用户与权限
  orders/        订单查询、审批和流转核心
  dashboard/     看板聚合、导出和 SSE
  admin/         用户、跳转规则和审批配置
  workflow/      6 个节点及多级审批模型
  notifications/ 企业微信通知和超时提醒
  db/            数据库会话与 Alembic 迁移
  main.py        FastAPI 入口
```

修改业务前先定位责任模块，避免把审批规则复制到前端或其他业务域。

## 8. 关键接口

- 认证：`/api/auth/login`、`/api/auth/me`
- 订单：`/api/orders`
- 审批：`/api/orders/{id}/approve`
- 当前级别：`/api/orders/{id}/level`
- 审批历史：`/api/orders/approvals/my`
- 看板：`/api/dashboard/*`
- 用户管理：`/api/admin/users*`
- 节点配置：`/api/admin/config/*`
- 健康检查：`/api/health`

接口字段以 FastAPI OpenAPI 为准，开发环境可访问 `http://localhost:8001/docs`。

## 9. 本地启动与验证

首次启动或依赖、镜像配置变化后执行：

```bash
docker compose up -d --build
```

常用地址：

- 前端：`http://localhost:3000`
- 后端文档：`http://localhost:8001/docs`
- Adminer：`http://localhost:8080`
- 健康检查：`http://localhost:8001/api/health`

源码已挂载到容器。修改 Vue 文件通常由 Vite HMR 更新，修改 Python 文件通常由 Uvicorn 自动重载。数据库迁移可执行：

```bash
docker exec damo-backend alembic upgrade head
```

提交前至少执行：

```bash
cd frontend
npm run test
npm run build
```

后端回归测试：

```bash
python -m unittest discover -s backend/tests
```

浏览器仍显示旧页面时，清理 Vite 缓存并重启前端容器：

```bash
docker exec damo-frontend sh -c "rm -rf /app/node_modules/.vite"
docker compose restart frontend
```

## 10. 协作开发约定

- 数据库结构变化必须新增 Alembic 迁移，禁止只改 ORM 模型。
- 审批权限、状态推进和版本快照必须由后端控制。
- 流程配置优先使用整节点编辑接口，确保一次发布的级别版本一致。
- 修改接口时同步检查前端 API 封装、页面调用、Schema 和测试。
- 不要修改运行中订单的 `level_version` 快照语义。
- 不要重新引入 `node_approvers` 或在用户管理中维护审批节点。
- 新增角色专属页面时，同时配置菜单、路由守卫和后端依赖校验。
- 提交内容应聚焦单一问题，并附带对应测试或验证结果。

## 11. 当前注意事项

- 用户管理页“同步企微用户”按钮当前绑定名称不一致，点击可能无效，暂未修复。
- 观察者菜单保留“我的审批”和“审批历史”，但服务端禁止观察者审批。
- 前端没有订单创建页面，创建订单目前依赖接口或外部系统。
- Docker Compose 中包含开发环境默认账号和 JWT 密钥，部署前必须改为安全配置。
- 前端构建可能提示包体较大，不影响当前功能，但后续可按页面或依赖继续拆分。
- 修改前端后若 HMR 未生效，优先检查 Vite 缓存，不要据旧页面判断代码未更新。

