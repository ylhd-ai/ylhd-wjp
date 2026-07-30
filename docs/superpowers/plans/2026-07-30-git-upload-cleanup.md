# Git Upload Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将当前有效项目以不含历史大文件的干净快照上传到 `HLHD工业agent/pgr`。

**Architecture:** 先完善忽略规则并形成当前有效源码快照，再从远程 `pgr` 初始提交创建新分支。新分支只增加一个项目快照提交，因此可快进推送且不会携带旧分支中的 Docker 镜像归档。

**Tech Stack:** Git、PowerShell、npm/Vitest、Vite、Python unittest

## Global Constraints

- 保留 `.codex/instructions.md`。
- 排除 `.workbuddy/`、`.agents/`、`.git-rewrite/` 和各类生成物。
- 保留正式回归测试和系统说明文档。
- 提交 `frontend/package-lock.json`。
- 不使用强制推送。

---

### Task 1: 调整上传规则

**Files:**
- Modify: `.gitignore`
- Add: `frontend/package-lock.json`
- Remove from tracking: `.workbuddy/memory/*.md`

**Interfaces:**
- Consumes: 当前 `pgr` 工作树。
- Produces: 只包含有效协作文件的源码快照。

- [ ] **Step 1: 更新 `.gitignore`**

加入本地工具状态、缓存、日志、归档和备份规则，删除 `package-lock.json` 忽略项。

- [ ] **Step 2: 验证规则**

Run: `git check-ignore -v .workbuddy/memory/2026-07-28.md .git-rewrite/index frontend/.env`

Expected: 三个路径均被对应规则忽略。

Run: `git check-ignore frontend/package-lock.json`

Expected: 返回码为 1，表示 lockfile 不再被忽略。

- [ ] **Step 3: 形成清理提交**

暂存 `.gitignore`、`frontend/package-lock.json`、计划文档，并从索引移除 `.workbuddy/`，但保留本地日志。

### Task 2: 创建干净快照分支

**Files:**
- Create branch: `pgr-clean`
- Base: `refs/remotes/HLHD工业agent/pgr`
- Snapshot source: local `pgr`

**Interfaces:**
- Consumes: Task 1 的清理提交。
- Produces: 远程初始提交加一个当前项目快照提交。

- [ ] **Step 1: 从远程创建分支**

Run: `git switch -c pgr-clean refs/remotes/HLHD工业agent/pgr`

Expected: 新分支跟踪远程 `pgr`。

- [ ] **Step 2: 复制当前有效快照**

Run: `git checkout pgr -- .`

Expected: 项目源码进入暂存区，忽略文件不在索引中。

- [ ] **Step 3: 提交快照**

Run: `git commit -m "feat: 导入工业流程多Agent系统"`

Expected: 分支历史仅包含远程初始提交和本次快照提交。

### Task 3: 验证并上传

**Files:**
- Test: `frontend/src/__tests__/*.spec.js`
- Test: `backend/tests/test_admin_user_permissions.py`

**Interfaces:**
- Consumes: `pgr-clean`。
- Produces: 更新后的远程 `HLHD工业agent/pgr`。

- [ ] **Step 1: 运行测试和构建**

Run: `npm.cmd test`

Expected: 2 个前端测试文件、9 项测试通过。

Run: `npm.cmd run build`

Expected: Vite 构建成功。

Run: `python -m unittest discover -s backend/tests`

Expected: 2 项后端测试通过。

- [ ] **Step 2: 检查提交内容**

确认历史不包含 `damo-images.tar`、`adminer.ta`、`.workbuddy/`，且最大对象小于 100 MiB。

- [ ] **Step 3: 推送并核对**

Run: `git push HLHD工业agent pgr-clean:pgr`

Expected: 快进更新远程 `pgr`。

Run: `git ls-remote HLHD工业agent refs/heads/pgr`

Expected: 远程提交号与本地 `pgr-clean` 一致。
