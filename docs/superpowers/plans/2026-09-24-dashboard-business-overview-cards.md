# 订单流转总览卡片优化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将订单流转总览顶部改为六张业务全览卡片，并让每张卡片的数值与订单列表筛选一致。

**Architecture:** 后端在现有看板汇总查询中增加本月新增、交期风险和当前节点超时三个聚合指标；订单列表服务使用相同的筛选条件提供明细跳转。前端只替换卡片配置和筛选编码，保留下方阶段分布和最近动态。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Pydantic v2、Vue 3 Composition API、Vitest、unittest。

## Global Constraints

- 不修改角色、权限和任何已有数据可见范围。
- 不新增数据库字段或迁移；复用 `orders` 和 `stage_sla_snapshots`。
- 每项行为先写失败测试，再写最小实现；当前任务全部完成后只创建一次中文 Git 提交。
- 六张卡片固定为：订单总量、在制订单、本月新增、本月结案、交期风险、节点超时。

---

### Task 1: 后端看板汇总与订单筛选

**Files:**
- Modify: `backend/app/dashboard/queries.py`
- Create: `backend/app/orders/dashboard_filters.py`
- Modify: `backend/app/dashboard/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Test: `backend/tests/test_dashboard.py`
- Test: `backend/tests/test_order_list_filters.py`

**Interfaces:**
- Consumes: `Order.status`、`Order.created_at`、`Order.updated_at`、`Order.delivery_date`、`Order.current_stage_code`、`Order.current_stage_entered_at`、`StageSlaSnapshot.deadline_at`。
- Produces: `SummaryResponse.month_new: int`、`SummaryResponse.delivery_risk: int`、`SummaryResponse.stage_overdue: int`，以及 `filter_type=month_new|delivery_risk|stage_overdue` 的订单列表。

- [ ] **Step 1: 写入失败的看板汇总测试**

在 `backend/tests/test_dashboard.py` 创建一张在制且 7 日内到期订单、一张已逾期订单、一张 8 日后到期订单、一张无交期订单和一张已结案订单；为其中一张在制订单创建与 `current_stage_code`、`current_stage_entered_at` 匹配且已过期的 `StageSlaSnapshot`。断言：

```python
self.assertEqual(4, overview["summary"]["month_new"])
self.assertEqual(2, overview["summary"]["delivery_risk"])
self.assertEqual(1, overview["summary"]["stage_overdue"])
```

再为同一订单加入历史进入时间的过期快照，断言节点超时仍为 `1`，证明按订单去重且不误用历史节点快照。

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
docker build -q -f backend/Dockerfile.test -t damo-backend-test backend
docker run --rm --entrypoint pytest damo-backend-test tests/test_dashboard.py -q
```

Expected: 因 `month_new`、`delivery_risk`、`stage_overdue` 尚不存在而失败。

- [ ] **Step 3: 编写最小后端实现**

在 `backend/app/dashboard/queries.py` 中：

```python
from app.workflow.calendar_models import StageSlaSnapshot

ACTIVE_ORDER_STATUSES = ("pending", "in_progress")

def _active_order_condition():
    return Order.status.in_(ACTIVE_ORDER_STATUSES)

def _delivery_risk_condition(now: datetime):
    return and_(
        _active_order_condition(),
        Order.delivery_date.is_not(None),
        Order.delivery_date < now + timedelta(days=8),
    )

def _stage_overdue_condition(now: datetime):
    return and_(
        _active_order_condition(),
        exists(select(StageSlaSnapshot.id).where(
            StageSlaSnapshot.order_id == Order.id,
            StageSlaSnapshot.stage_code == Order.current_stage_code,
            StageSlaSnapshot.entered_at == Order.current_stage_entered_at,
            StageSlaSnapshot.deadline_at < now,
        )),
    )
```

在 `get_summary` 中用 `_scope_orders` 分别聚合当前自然月新建、本月结案、交期风险和节点超时；向返回字典和 `SummaryResponse` 添加三个字段。保留旧字段以兼容既有接口消费者，但前端不再读取它们。

在 `backend/app/orders/service.py` 复用同样的三个条件，为 `month_new`、`delivery_risk`、`stage_overdue` 增加 `filter_type` 分支；总量卡片不传 `filter_type`。在 `backend/app/orders/routes.py` 的参数说明中补齐三个新编码。

- [ ] **Step 4: 写入失败的列表筛选测试**

在 `backend/tests/test_order_list_filters.py` 使用同一类订单数据，分别调用：

```python
items, total = await service.list_orders(db, user, filter_type="month_new")
items, total = await service.list_orders(db, user, filter_type="delivery_risk")
items, total = await service.list_orders(db, user, filter_type="stage_overdue")
```

断言每种筛选只返回符合对应指标的订单；`delivery_risk` 不返回无交期、8 日后到期和已结案订单；`stage_overdue` 不因历史快照误返回订单。

- [ ] **Step 5: 运行测试并确认失败**

Run:

```powershell
docker run --rm --entrypoint pytest damo-backend-test tests/test_order_list_filters.py -q
```

Expected: 因新增筛选编码尚未处理或返回错误订单而失败。

- [ ] **Step 6: 运行后端测试并确认通过**

Run:

```powershell
docker build -q -f backend/Dockerfile.test -t damo-backend-test backend
docker run --rm --entrypoint pytest damo-backend-test tests/test_dashboard.py tests/test_dashboard_scope.py tests/test_order_list_filters.py -q
```

Expected: 全部通过。

### Task 2: 前端六张业务总览卡片

**Files:**
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/utils/constants.js`
- Test: `frontend/src/__tests__/dashboard-overview.spec.js`

**Interfaces:**
- Consumes: `/api/dashboard/overview` 的 `summary.total_orders`、`in_progress`、`month_new`、`month_completed`、`delivery_risk`、`stage_overdue`。
- Produces: 六张可点击的中文卡片；点击后请求订单列表的对应筛选参数。

- [ ] **Step 1: 写入失败的前端测试**

在 `frontend/src/__tests__/dashboard-overview.spec.js` 增加断言：

```javascript
expect(source).toContain("label: '订单总量'")
expect(source).toContain("label: '在制订单'")
expect(source).toContain("label: '本月新增'")
expect(source).toContain("label: '本月结案'")
expect(source).toContain("label: '交期风险'")
expect(source).toContain("label: '节点超时'")
expect(source).not.toContain("label: '当前待处理'")
expect(source).not.toContain("label: 'ERP 同步异常'")
expect(source).not.toContain("label: 'PMC 阶段'")
```

同时断言卡片使用 `month_new`、`delivery_risk`、`stage_overdue`，总量卡片不传筛选条件。

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
npm.cmd test -- --run src/__tests__/dashboard-overview.spec.js
```

Expected: 因旧卡片配置仍存在而失败。

- [ ] **Step 3: 编写最小前端实现**

在 `DashboardPage.vue` 的 `summary` 初始状态中增加：

```javascript
month_new: 0,
delivery_risk: 0,
stage_overdue: 0,
```

将 `summaryCards` 改为：

```javascript
[
  { key: 'total_orders', label: '订单总量', value: summary.value.total_orders || 0, helper: '当前全部订单', tone: 'blue', filterKey: '' },
  { key: 'in_progress', label: '在制订单', value: summary.value.in_progress || 0, helper: '尚未结案的订单', tone: 'green', filterKey: 'in_progress' },
  { key: 'month_new', label: '本月新增', value: summary.value.month_new || 0, helper: '本月新建订单', tone: 'blue', filterKey: 'month_new' },
  { key: 'month_completed', label: '本月结案', value: summary.value.month_completed || 0, helper: '本月完成归档', tone: 'green', filterKey: 'month_completed' },
  { key: 'delivery_risk', label: '交期风险', value: summary.value.delivery_risk || 0, helper: '已逾期或 7 日内到期', tone: 'orange', filterKey: 'delivery_risk' },
  { key: 'stage_overdue', label: '节点超时', value: summary.value.stage_overdue || 0, helper: '超过当前节点时限', tone: 'red', filterKey: 'stage_overdue' },
]
```

更新 `handleCardClick`：空 `filterKey` 时调用 `goOrders()`，其他情况传入 `{ filter_type: filterKey }`。在 `constants.js` 添加三个筛选编码的中文名称，供订单列表筛选提示复用。

- [ ] **Step 4: 运行前端测试并确认通过**

Run:

```powershell
npm.cmd test -- --run src/__tests__/dashboard-overview.spec.js
```

Expected: 通过。

### Task 3: 集成验证与单次提交

**Files:**
- Modify: `docs/superpowers/specs/2026-09-24-dashboard-business-overview-cards-design.md`
- Create: `docs/superpowers/plans/2026-09-24-dashboard-business-overview-cards.md`

**Interfaces:**
- Consumes: 任务 1 的后端数据接口和任务 2 的前端卡片。
- Produces: 可构建、可点击筛选的看板卡片实现与随代码提交的设计、计划文档。

- [ ] **Step 1: 执行相关前后端回归测试**

Run:

```powershell
docker build -q -f backend/Dockerfile.test -t damo-backend-test backend
docker run --rm --entrypoint pytest damo-backend-test tests/test_dashboard.py tests/test_dashboard_scope.py tests/test_order_list_filters.py -q
npm.cmd test -- --run src/__tests__/dashboard-overview.spec.js
npm.cmd run build
```

Expected: 后端和前端测试、前端构建全部通过。

- [ ] **Step 2: 重建并验证运行环境**

Run:

```powershell
docker compose up -d --build backend frontend
Invoke-WebRequest http://localhost/ -UseBasicParsing
```

Expected: 两个服务启动，首页返回 HTTP 200。

- [ ] **Step 3: 差异检查并创建单次中文提交**

Run:

```powershell
git diff --check
git add backend/app/dashboard/queries.py backend/app/dashboard/schemas.py backend/app/orders/service.py backend/app/orders/routes.py backend/tests/test_dashboard.py backend/tests/test_order_list_filters.py frontend/src/pages/DashboardPage.vue frontend/src/utils/constants.js frontend/src/__tests__/dashboard-overview.spec.js docs/superpowers/specs/2026-09-24-dashboard-business-overview-cards-design.md docs/superpowers/plans/2026-09-24-dashboard-business-overview-cards.md
git commit -m "优化订单流转总览卡片"
```

Expected: 仅暂存当前任务文件，提交摘要通过中文校验钩子。

## 自检结论

- 设计中的六张卡片均在任务 1、任务 2 中有对应实现和测试。
- 不涉及表结构变化，因此不需要 Alembic 迁移。
- 计划未包含权限、ERP 同步流程、工作日历或下方看板区块的无关修改。
- 无 `TODO`、`TBD` 或未定义接口；提交策略已按仓库“一个任务一次提交”的规则替换通用分段提交要求。
