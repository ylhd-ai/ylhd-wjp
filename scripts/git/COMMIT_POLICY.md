# Git 提交约束

本目录和 `.githooks/` 负责仓库提交检查。

## 必须执行

- 修改业务代码后必须运行对应测试、构建或部署验证。
- 数据库、权限和安全修改必须验证迁移或运行状态。
- 提交前执行 `git diff --check`。
- 提交摘要必须包含中文描述。

## 默认禁止提交

- 测试文件：`backend/tests/`、`frontend/src/__tests__/`、`*.test.*`、`*.spec.*`。
- 本地配置和敏感信息：`.env`、数据库文件和私有密钥。
- 运行和构建产物：`node_modules/`、`.venv/`、`__pycache__/`、`dist/`、日志和服务状态文件。
- 预览临时文件：`.superpowers/brainstorm/`。
- 仅用于规划、设计或评审的草稿：`docs/superpowers/plans/`、`docs/superpowers/specs/`。

这些类型同时写入根目录 `.gitignore`。对历史上已经跟踪的文件，需要从 Git 索引解除跟踪一次；本地文件继续保留。

测试必须编写并执行，但测试结果不等于测试文件需要提交。提交前由 `.githooks/pre-commit` 进行兜底检查，防止使用强制添加绕过忽略规则。
