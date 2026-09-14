# 工业智能审批系统：协作开发说明

## 1. 文档边界

本文件描述当前运行实现。README、前端说明和后端说明应与代码同步更新。`docs/superpowers/specs` 和 `docs/superpowers/plans` 保存历史设计、方案和实施记录，不应为了“看起来一致”而改写历史。

## 2. 代码职责

| 区域 | 责任 |
|---|---|
| `frontend/src/pages` | 询案、待办、订单详情、历史、配置等页面 |
| `frontend/src/components` | 审批流、连续流转、OnlyOffice 编辑器等组件 |
| `frontend/src/api` | 前端 API 封装 |
| `backend/app/orders` | 询案、附件、审批、历史、归档与 OnlyOffice 回调 |
| `backend/app/workflow` | 6 个大节点和资料小节点定义、审批层模型 |
| `backend/app/admin` | 用户、资料处理人、跳转规则和节点审批配置 |
| `backend/app/dashboard` | 看板聚合、7 天动态保留和 SSE |
| `backend/app/db/migrations` | 数据库结构迁移 |

## 3. 业务边界与关键约束

1. 六个大审批节点 ID 固定为 1–6，不得重编号。
2. 资料小节点不是审批层级；其处理人通过 `order_stage_assignees` 配置，完成资料流转不新增 `level_approval_records`。
3. 审批配置的唯一来源是 `node_approval_levels + level_approvers`，不得恢复 `node_approvers`。
4. 运行中订单使用 `order_current_levels.level_version` 快照；编辑节点配置不能强行改写在途订单的审批版本。
5. 发起人不得审批自己的询案。新询案创建必须校验客户下单首层存在足够的非发起人审批人。
6. 附件版本不可覆盖；只有原上传人可以删除，管理员、当前处理人或当前审批人可以上传和编辑。
7. “补充立项单”未填写立项号不得流转；进入下 ERP 订单时必须成功归档暂存文件夹。
8. OnlyOffice 仅编辑 `.xlsx`，前端必须保留 `/onlyoffice/` 与 `/cache/` 代理，避免编辑器资源被 SPA 回退。
9. 最近动态保留 7 天，清理只作用于 `dashboard_activity`，禁止清理完整审批和流转历史。

## 4. 权限矩阵

| 操作 | 管理员 | 审批人 | 观察者 |
|---|---:|---:|---:|
| 查看订单 | 全部 | 负责、发起、已审批或当前资料处理的订单 | 全部 |
| 发起询案 | 否 | 取决于 `can_create_orders` | 取决于 `can_create_orders` |
| 查看询案发起历史 | 否 | 仅本人发起记录 | 全部 |
| 处理资料小节点 | 可维护配置，不作为处理人待办 | 当前处理人 | 当前处理人 |
| 审批大节点 | 否 | 当前层级绑定本人且非发起人 | 当前层级绑定本人且非发起人 |
| 查看审批节点明细 | 全部 | 仅本人所属审批节点 | 全部 |
| 配置用户与流程 | 是 | 否 | 否 |

## 5. 变更流程

涉及业务逻辑的修改必须遵循：先写/更新回归测试，确认失败，再完成最小修复，运行相关测试与全量测试，重建受影响容器，并以真实角色和接口验证。

涉及前端、Nginx、OnlyOffice 或 Docker Compose 时，必须验证用户实际访问的 `http://10.0.0.176`，不能仅验证源码或容器内部地址。OnlyOffice 异常排查优先检查：容器健康、`/onlyoffice/` 脚本加载、`/cache/` 二进制响应、签名文件下载以及回调保存；禁止通过关闭日志限制来排查问题。

涉及数据清理、用户重置或文件夹删除时，必须先得到明确授权并核对目标路径。`reset_demo_orders_and_users.py --confirm-delete-orders` 会删除订单及关联记录，只能在用户明确要求后运行。

## 6. 提交前检查

```powershell
cd backend
$env:PYTHONPATH='.'
python -m unittest discover -s tests -p 'test_*.py'
cd ../frontend
npm.cmd run test
npm.cmd run build
cd ..
docker compose up -d --build backend frontend
docker compose ps
```

同时检查 `git diff --check`，并将接口、权限、部署或业务规则的变化同步到 README、前端说明和后端说明。Git 提交信息使用中文概括变更内容。
