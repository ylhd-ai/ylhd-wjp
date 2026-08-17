# 工业智能审批系统：后端说明

## 1. 架构与启动

后端使用 FastAPI、SQLAlchemy Async、Alembic、MySQL、Redis 和 JWT/bcrypt。服务入口为 `backend/app/main.py`，启动时自动执行 Alembic 迁移、补齐孤立审批状态、回填最近 7 天看板活动并启动每小时清理任务。

`backend/entrypoint.sh` 在容器中执行 `alembic upgrade head` 后启动 Uvicorn。`DEV=1` 时使用 `--reload`；生产 compose 默认 `DEV=0`。

## 2. 领域模型

- `orders`：询案/订单基础字段，包含 `inquiry_no`、`project_no`、当前大节点、当前阶段和状态；
- `order_history`：询案发起、资料小节点完成、大节点通过/驳回、跳过等流转审计；
- `node_approval_levels`、`level_approvers`：大节点多级审批配置与审批人绑定；
- `order_current_levels`：运行中订单当前审批层及版本快照；
- `level_approval_records`、`approvals`：层级操作和兼容审批记录；
- `inquiry_files`、`inquiry_file_versions`、`inquiry_file_events`：逻辑附件、历史兼容记录和附件事件；新附件只使用询案目录中的直存文件。
- `inquiry_editor_sessions`：OnlyOffice 编辑会话状态，包括打开状态、未保存变更、保存错误和最近保存时间；由 011 迁移创建。
- `order_archives`：下 ERP 前的询案目录归档记录；
- `dashboard_activity`：看板最近动态副本，独立于完整流转历史。

## 3. 连续流程

资料阶段定义在 `app/workflow/inquiry_stages.py`。非审批资料阶段为：报价 BOM 补充、确认最终价格、出图邮件上传、确认出图、立项单提交、补充立项单、研发资料确认。审批阶段为：客户下单、下 ERP 订单、订单评审、采购订单申请、出货申请、出货财务复核。

资料阶段完成由当前阶段处理人调用 `POST /api/orders/{id}/complete-stage`。资料阶段驳回由当前阶段处理人调用 `POST /api/orders/{id}/reject-stage`，必须填写 `comment`；服务只会按阶段定义退回同一大节点内紧邻的上一资料阶段，不允许跨大节点、退至审批阶段或退至询案发起，并写入 `order_history.action=stage_reject`，保留附件与立项号。进入审批阶段时会创建/切换 `order_current_levels`；从研发资料确认进入下 ERP 订单前调用 `archive_inquiry_folder()` 归档附件目录。资料阶段不是审批阶段：`can_approve()`、审批待办查询和审批执行都会以 `current_stage_code` 判断阶段类型并拒绝资料节点；启动时还会清理资料节点上遗留的 `order_current_levels`，避免资料未走完便出现审批入口。

“补充立项单”阶段由 `PUT /api/orders/{id}/project-no` 更新立项号；未填写立项号时资料流转返回 `409`。

## 4. 审批与权限

`can_approve()` 是审批资格的唯一判断：订单必须处于审批阶段，且用户必须是 `approver` 或 `viewer`、绑定订单当前层和版本、当前层处于 `in_progress`、本轮尚未处理，并且不是订单发起人。管理员不能进入审批接口。

大节点采用版本快照：运行中订单按进入该节点时的 `level_version` 审批；新的节点配置仅用于之后进入该节点的订单。顺序层任一审批人通过后完成该层；并行层累计达到 `required_count` 才完成。

审批通过时，如仍有下一层则留在原大节点；全部层级完成后按连续阶段进入下一资料/审批阶段。传统跳转规则在非连续阶段兼容路径中使用，跨越的节点写入 `skip` 历史。驳回支持 `current_node_start`、`prev_level` 与 `prev_node`。

创建询案前，`create_inquiry()` 校验客户下单的第一审批层，排除发起人后可用审批人数必须不少于 `required_count`，防止发起人自审限制导致流程无法继续。

订单详情范围：观察者与管理员可查看；普通审批人仅能查看当前负责节点、本人发起、本人曾审批或当前资料处理的订单。观察者可以查看全部审批节点明细；普通审批人只能查看自己被配置为审批人的节点明细。

## 5. 附件与 OnlyOffice

附件根目录通过环境变量配置：

- `INQUIRY_STAGING_ROOT=/data/inquiry-staging`，宿主机映射到 `E:\数据文件\询案暂存`；
- `INQUIRY_ARCHIVE_ROOT=/data/inquiry-archive`，宿主机映射到 `E:\最终的共享文件`。

每份附件以原始名称直接存放在 `E:\数据文件\询案暂存\{询案号}` 中，仅保留最新文件。新上传同名返回 `409` 和“命名存在冲突，请改名后再上传”；在线保存使用临时文件后覆盖原文件，不创建版本文件或附件子目录。管理员、当前资料处理人或当前审批人可上传、编辑；只有原上传人能删除。删除接口会在软删除记录前，以受限路径解析清理暂存区内当前直存文件和该附件的历史版本文件，绝不清理归档目录。`.xls`、`.xlsx` 等允许类型由后端按单文件 20 MB、每询案 10 个附件校验；前端 Nginx 同步设置 `client_max_body_size 20m`。

OnlyOffice 配置由 `GET /api/orders/{id}/files/{file_id}/editor-config` 生成，并创建或刷新编辑会话；`GET /api/orders/{id}/editor-sessions` 用于查询保存状态。`.xls/.xlsx` 均可在线编辑；编辑器文档键由订单、附件和内容哈希生成，仅使用 ASCII 安全字符，避免中文原文件名导致 OnlyOffice 初始化失败。正常关闭后的状态 2 回调和携带下载地址的状态 6 回调都会下载并覆盖保存文件；状态 3/7 会记录保存错误。资料流转前若存在打开会话、未保存变更或保存错误，后端返回 `409`。OnlyOffice 文档下载与回调使用 Docker 内部 `APP_INTERNAL_URL=http://backend:8001`，浏览器加载地址仍使用外部 `APP_BASE_URL`。

## 6. 主要 API

| 功能 | 接口 |
|---|---|
| 登录/当前用户 | `POST /api/auth/login`、`GET /api/auth/me` |
| 询案发起 | `POST /api/orders/inquiries` |
| 订单列表/详情 | `GET /api/orders`、`GET /api/orders/{id}` |
| 询案发起历史 | `GET /api/orders/entry-history` |
| 我的待办 | `GET /api/orders/tasks/my` |
| 审批/驳回 | `POST /api/orders/{id}/approve` |
| 当前层/审批流/节点明细 | `GET /api/orders/{id}/level`、`/approval-flow`、`/approval-flow/nodes/{node_id}/detail` |
| 流转/审批历史 | `GET /api/orders/{id}/history`、`GET /api/orders/approvals/my` |
| 附件 | `GET/POST /api/orders/{id}/files`、下载、删除、`editor-config`、`GET /api/orders/{id}/editor-sessions`、OnlyOffice 回调 |
| 资料流转/驳回/立项号 | `POST /api/orders/{id}/complete-stage`、`POST /api/orders/{id}/reject-stage`、`PUT /api/orders/{id}/project-no` |
| 管理配置 | `/api/admin/users`、`/api/admin/config/stage-assignees`、`/api/admin/config/transitions`、`/api/admin/config/node-tree` |
| 看板 | `/api/dashboard/overview`、`/risk-orders`、`/recent-activity`、`/sse/stream` |

`GET /api/orders/entry-history` 始终返回 `{items,total,page,page_size}`。普通用户只获得自己发起的记录，观察者获取全部记录，管理员返回 `403`。

## 7. 看板保留策略

最近订单动态只查询 `dashboard_activity` 最近 7 天的数据，默认与最大页大小均为 10。清理任务每小时删除过期活动副本；不会删除 `orders`、`order_history`、`approvals` 或附件操作记录。

## 8. 测试与部署

```powershell
cd backend
$env:PYTHONPATH='.'
python -m unittest discover -s tests -p 'test_*.py'
cd ..
docker compose up -d --build backend frontend
docker compose ps
```

部署后至少验证 `/api/health`、询案发起历史分页、当前审批人的 `can_user_approve`，以及 OnlyOffice 健康状态。
