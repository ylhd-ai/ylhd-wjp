# 询案财务参考价小节点实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在报价BOM补充后增加财务参考价小节点，并将原确认最终价格节点改名为客户已确认价格。

**Architecture:** 以稳定的 `finance_reference_price` 阶段编码插入 `STAGES` 和前端连续流转定义。原 `final_price_confirm` 编码不变，数据库迁移只补充 `cw` 的阶段处理人映射，不迁移已有订单状态。

**Tech Stack:** FastAPI、SQLAlchemy、Alembic、Vue 3、Vitest、unittest。

## Global Constraints

- 小节点从新增位置起自动顺延，展示顺序为 1–16。
- 大审批节点编号 1–6 不变。
- 既有订单的 `final_price_confirm` 继续有效。
- 新节点默认处理人为 `cw`，管理员仍可在流程配置中维护。

---

### Task 1: 先建立阶段顺序与兼容性测试

**Files:**
- Modify: `backend/tests/test_inquiry_workflow.py`
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] **Step 1: 写失败的后端阶段定义测试**

断言 `finance_reference_price` 紧跟 `bom_supplement`，其标签为“财务已给出参考价”；断言既有 `final_price_confirm` 的标签为“客户已确认价格”，且其上一个资料节点为新节点。

- [ ] **Step 2: 运行后端测试并确认失败**

Run: `python -m unittest backend.tests.test_inquiry_workflow.InquiryWorkflowTest.test_finance_reference_price_stage_is_inserted_before_customer_price`

- [ ] **Step 3: 写失败的前端连续流转测试**

断言 `buildContinuousStages('finance_reference_price')` 的第 3 项为当前处理，第四项为“客户已确认价格”。

- [ ] **Step 4: 运行前端测试并确认失败**

Run: `npm test -- --run src/__tests__/approval-workflow.spec.js`

### Task 2: 实现阶段定义、默认处理人与展示顺序

**Files:**
- Modify: `backend/app/workflow/inquiry_stages.py`
- Modify: `backend/scripts/reset_demo_orders_and_users.py`
- Modify: `frontend/src/components/ContinuousFlow.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/approval-workflow.spec.js`

- [ ] **Step 1: 插入稳定阶段编码**

在 `BOM_SUPPLEMENT` 后定义 `FINANCE_REFERENCE_PRICE = 'finance_reference_price'`；将 BOM 节点的下一节点改为新编码；新节点下一节点为 `FINAL_PRICE_CONFIRM`；把原标签改为“客户已确认价格”。

- [ ] **Step 2: 配置默认财务处理人**

在演示初始化脚本中将 `FINANCE_REFERENCE_PRICE` 映射至 `cw`。

- [ ] **Step 3: 同步前端展示与历史名称映射**

在 `ContinuousFlow.vue` 和订单详情的 `stageLabels` 中增加新编码和标签，保持现有阶段编码不变。

- [ ] **Step 4: 运行 Task 1 测试并确认通过**

Run: 后端对应 unittest 与前端对应 Vitest；Expected: PASS。

### Task 3: 为现有数据库补充财务处理人

**Files:**
- Create: `backend/app/db/migrations/versions/012_add_finance_reference_price_stage.py`
- Test: `backend/tests/test_inquiry_workflow.py`

- [ ] **Step 1: 写失败的默认处理人迁移契约测试**

断言新阶段处理人配置可保存 `cw`，并且其余阶段分配不变。

- [ ] **Step 2: 创建幂等迁移**

查询 `users.wecom_userid = 'cw'`，仅在用户存在且尚未配置时，插入 `order_stage_assignees(stage_code='finance_reference_price', user_id=<cw id>)`；降级仅删除该阶段的分配。

- [ ] **Step 3: 运行迁移与测试**

Run: `alembic upgrade head` 后运行相关 unittest；Expected: migration 版本从 011 升至 012，测试 PASS。

### Task 4: 运行验证与部署

**Files:**
- Modify: `docs/superpowers/specs/2026-09-16-inquiry-finance-price-stage-design.md`

- [ ] **Step 1: 更新设计文档的实施状态**

记录代码、迁移和测试完成情况。

- [ ] **Step 2: 重建容器**

Run: `docker compose up -d --build --force-recreate backend frontend`

- [ ] **Step 3: 验证 API 和页面流程数据**

验证管理员阶段处理人接口包含新节点且处理人为 `cw`；验证订单详情返回新标签顺序。

- [ ] **Step 4: 一次性提交**

使用中文摘要提交本任务涉及的代码、迁移、测试和文档。
