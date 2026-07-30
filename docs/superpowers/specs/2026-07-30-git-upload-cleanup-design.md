# Git 上传清理设计

## 目标

将当前有效代码上传到 `HLHD工业agent/pgr`，同时排除 Docker 镜像归档、本地开发状态、缓存、日志和数据库备份。

## 方案

采用干净快照方式：

1. 保留远程 `pgr` 的初始提交。
2. 完善 `.gitignore`，防止无关文件再次进入版本库。
3. 保留 `.codex/instructions.md`、正式回归测试和项目说明文档。
4. 提交 `frontend/package-lock.json`，固定前端依赖版本。
5. 从远程 `pgr` 创建干净分支，只提交当前有效项目快照。
6. 验证快照不存在大于 100 MiB 的对象，再以快进方式推送到远程 `pgr`。

## 忽略范围

- 本地工具状态：`.workbuddy/`、`.agents/`、`.git-rewrite/`
- 前端依赖和产物：`node_modules/`、`dist/`、`.vite/`、覆盖率目录
- Python 缓存和测试缓存
- `.env` 等本地环境配置，但允许 `.env.example`
- 本地数据库、日志和临时文件
- Docker 镜像及压缩归档：`*.tar`、`*.ta`、`*.tgz`、`*.zip`、`*.7z`
- 数据库备份和转储文件

## 保留范围

- 前后端源码、Dockerfile、Compose 和 Alembic 迁移
- `.codex/instructions.md`
- `frontend/src/__tests__/` 和 `backend/tests/`
- 三份系统说明文档
- `frontend/package-lock.json`

## 验证

- 前端测试和生产构建通过。
- 后端回归测试通过。
- 干净分支工作区无意外文件。
- 提交历史不包含 `damo-images.tar`、`adminer.ta` 或其他超限对象。
- 远程 `pgr` 提交号与本地干净分支一致。
