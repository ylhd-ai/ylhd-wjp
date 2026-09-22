# ERP 会话稳定性修复 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 ERP 的定时同步和手动操作共用稳定会话，并正确展示当前同步结果。

**Architecture:** 新增共享 ERP 网关，用一个客户端和操作锁协调所有金蝶访问。状态同步服务统一写入成功或失败审计记录，路由按当前节点读取对应结果。客户端在会话失效和传输异常时采用递增等待重试。

**Tech Stack:** Python 3.12、FastAPI、async SQLAlchemy、httpx、unittest、Vue 3、Vitest。

## Global Constraints

- 不写入或输出金蝶密码、Cookie、Token。
- 不新增数据库迁移，复用 `erp_sync_runs`。
- 只暂存本任务的代码、测试和本文档。
- 每项行为先写失败测试，再写最小实现。

---

### Task 1: 共享 ERP 网关

**Files:**
- Create: `backend/app/erp/gateway.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/erp/routes.py`
- Modify: `backend/app/erp/sync_scheduler.py`
- Test: `backend/tests/test_erp_gateway.py`

- [ ] **Step 1: 写失败测试**：两个并发调用共享一个底层客户端，第二个调用必须等待第一个完成。
- [ ] **Step 2: 运行测试并确认失败**：`python -m pytest backend/tests/test_erp_gateway.py -v`。
- [ ] **Step 3: 实现共享网关**：网关持有一个 `KingdeeClient` 和一个操作锁，提供销售订单、计划订单、物料单据查询方法；在 FastAPI 生命周期创建和关闭；路由、调度器从同一网关调用。
- [ ] **Step 4: 运行网关测试并确认通过。**

### Task 2: 会话恢复退避

**Files:**
- Modify: `backend/app/erp/kingdee_client.py`
- Modify: `backend/tests/test_erp_session_recovery.py`

- [ ] **Step 1: 写失败测试**：会话连续失效时客户端按配置重新登录并调用延迟函数后重放请求；传输异常的重试同样调用延迟函数。
- [ ] **Step 2: 运行测试并确认失败。**
- [ ] **Step 3: 实现最小退避**：每次可重试失败前等待递增秒数；耗尽次数后保留原始异常。
- [ ] **Step 4: 运行会话恢复测试并确认通过。**

### Task 3: 当前同步结果与页面状态

**Files:**
- Modify: `backend/app/erp/service.py`
- Modify: `backend/app/erp/routes.py`
- Modify: `backend/app/erp/sync_scheduler.py`
- Modify: `backend/tests/test_erp_order_service.py`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/erp-status-visibility.spec.js`

- [ ] **Step 1: 写失败测试**：成功状态同步创建成功记录；路由对自动节点读取同类最新失败，对人工节点返回空错误。
- [ ] **Step 2: 运行测试并确认失败。**
- [ ] **Step 3: 实现同步结果记录**：状态刷新包装为一次 `ErpSyncRun`，无论成功、等待或失败均更新记录；手动刷新返回明确失败结果。
- [ ] **Step 4: 实现详情筛选**：仅当前 ERP 自动节点读取相同 `sync_kind` 的最后结果；成功不显示错误。
- [ ] **Step 5: 运行后端和前端定向测试并确认通过。**

### Task 4: 集成验证与交付

**Files:**
- Verify: `backend/tests/test_erp_gateway.py`
- Verify: `backend/tests/test_erp_session_recovery.py`
- Verify: `backend/tests/test_erp_order_service.py`
- Verify: `frontend/src/__tests__/erp-status-visibility.spec.js`

- [ ] **Step 1:** 运行 ERP 后端测试和完整前端 Vitest。
- [ ] **Step 2:** 运行前端生产构建及 `git diff --check`。
- [ ] **Step 3:** 仅暂存本任务文件并提交中文摘要。
- [ ] **Step 4:** 重建前后端容器，核验容器运行状态。
