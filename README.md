# Damo — 工业生产审批流程系统

基于 FastAPI + Vue 3 的多级审批工作流系统，支持 6 个节点的完整工业生产流程，每个节点内支持多级别（并行/顺序）审批。

## 架构

| 层 | 技术栈 | 端口 |
|---|---|---|
| 前端 | Vue 3 + Naive UI + Vite | 3000 |
| 后端 | FastAPI + SQLAlchemy (async) + Alembic | 8001 |
| 数据库 | MySQL 8.0 | 3306 |
| 缓存 | Redis 7 | 6379 |
| 数据库管理 | Adminer | 8080 |

## 快速启动（本地 Docker）

```bash
# 1. 启动所有服务
docker compose up -d

# 2. 访问
# 前端：http://localhost:3000
# 后端 API 文档：http://localhost:8001/docs
# Adminer（数据库管理）：http://localhost:8080
```

## 在 GitHub Codespaces 中运行

1. 点击仓库上方的 `Code` → `Codespaces` → `Create codespace on main`
2. Codespaces 会自动启动 docker-compose（通过 `.devcontainer/devcontainer.json`）
3. 访问端口 3000 / 8001 / 8080

## 默认登录账号

| 用户名 | 角色 | 密码 |
|---|---|---|
| admin | 管理员 | admin123 |
| user1 | 审批人1 | admin123 |
| user2 | 审批人2 | admin123 |
| user3 | 审批人3 | admin123 |
| boss | 观察者 | admin123 |

## 核心功能

- **6 节点流程**：订单录入 → 技术评审 → 生产排期 → 生产执行 → 质检验收 → 尾款结清
- **多级审批**：每个节点支持多个审批级别，支持并行/顺序模式
- **节点级版本控制**：每次编辑节点生成完整大流程快照，可回滚到历史版本
- **权限隔离**：审批人只能看到自己负责节点/级别的订单
- **Dashboard**：实时数据全览（今日新增、进行中、异常订单等）

## 开发模式

开发模式下源码挂载到容器，支持热更新：

```bash
# 后端：改 python 文件后自动 reload（uvicorn --reload）
# 前端：改 vue 文件后浏览器自动 HMR（Vite dev server）

docker compose up -d
```

切换生产模式：

```bash
DEV=0 docker compose up -d backend
```

## CI/CD

每次 push 到 main 分支时，GitHub Actions 自动：
- 启动 MySQL + Redis 服务
- 运行 Alembic 迁移
- 验证后端启动
- 构建前端
