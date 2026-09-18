# ERP 订单注入与物料详情同步实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将询案流程的 PMC 阶段接入金蝶只读数据，实现销售订单绑定、触发式状态流转、后台物料详情刷新和人工齐料确认。

**Architecture:** 在 `backend/app/erp/` 建立独立的金蝶客户端、数据模型、同步服务和后台调度器。订单路由仅校验权限和编排响应，ERP 服务在持久化快照后以稳定阶段编码推进可由金蝶明确判断的节点；前端通过独立组件展示选择、状态与采购申请—采购订单两层物料详情。

**Tech Stack:** Python 3.12、FastAPI、Pydantic v2、SQLAlchemy AsyncSession、Alembic、httpx、MySQL、Vue 3 Composition API、Naive UI、Vitest、unittest。

## Global Constraints

- 本期只读金蝶；禁止调用保存、提交、审核、下推或其他写接口。
- 金蝶连接信息仅由后端 `.env` 环境变量读取；不得改动 `.env.example`，不得在前端、数据库日志或提交中记录密码、Cookie 或 Token。
- 使用 `FID + FSaleOrderEntry_FEntryID` 绑定销售订单明细；立项号只能用于候选查询或来源关系缺失时的兜底关联。
- 不读取 BOM、不计仓库库存；齐料只比较采购、委外、自制单据的实际入库数量。
- 采购申请与采购订单不得重复累计；采购完成条件是关联采购订单累计入库数量 `>=` 采购申请数量。
- 自动流转仅用于 ERP 可明确判定的“ERP 订单已审核通过”“PMC 运算完成”和物料已满足后进入“物料齐套确认”待办；“审批下推计划订单完成”“物料齐套确认”必须人工完成。
- 节点编码 `supply_orders_released` 保持不变，显示名称改为“采购/委外/自制单物料详情”。
- 所有数据库变更新增 Alembic migration；重复刷新幂等，失败保留最近一次成功快照且不回退流程。
- 当前用户任务完成后一次性暂存本任务文件、本地中文提交；不推送远端。

---

## 文件结构与职责

| 路径 | 职责 |
|---|---|
| `backend/app/erp/kingdee_client.py` | 金蝶登录、Cookie 会话、分页查询、业务错误解析；不包含流程规则。 |
| `backend/app/erp/contracts.py` | 金蝶候选订单和供应单据的不可变数据结构、常量与数量规范化函数。 |
| `backend/app/erp/models.py` | ERP 订单绑定、ERP 快照、供应物料快照、同步运行记录 ORM 模型。 |
| `backend/app/erp/schemas.py` | ERP 绑定、刷新、详情查询的 Pydantic 请求/响应模型。 |
| `backend/app/erp/service.py` | 绑定、快照写入、关联、数量判定、幂等自动流转和权限判断。 |
| `backend/app/erp/scheduler.py` | 持久化到期任务扫描、首次刷新和周期刷新循环。 |
| `backend/app/erp/routes.py` | ERP 子资源 HTTP 路由；只调用 service 并声明 `response_model`。 |
| `backend/app/db/migrations/versions/014_add_erp_order_material_sync.py` | 所有 ERP 同步表、索引和回滚逻辑。 |
| `backend/app/config.py`、`backend/app/main.py` | 金蝶环境配置、ERP 路由和调度器生命周期。 |
| `backend/app/orders/service.py`、`backend/app/orders/schemas.py`、`backend/app/orders/routes.py` | 将人工节点动作与 ERP 服务衔接，保持既有订单 API 兼容，并拒绝开发者管理员读取业务订单。 |
| `backend/app/auth/middleware.py`、`backend/app/dashboard/routes.py` | 提供后端业务数据访问校验，禁止开发者管理员读取 ERP、订单和看板业务数据。 |
| `backend/app/workflow/inquiry_stages.py` | 供应物料详情节点显示名称和自动来源属性。 |
| `frontend/src/api/erp.js` | ERP API 请求的唯一入口。 |
| `frontend/src/components/ErpOrderBindingPanel.vue` | 销售订单候选、选择与绑定状态展示。 |
| `frontend/src/components/ErpMaterialDetailPanel.vue` | 供应物料详情、采购上下层、状态和刷新信息展示。 |
| `frontend/src/pages/OrderDetailPage.vue` | 按当前阶段装配 ERP 面板，保留人工节点按钮。 |
| `frontend/src/utils/constants.js`、`frontend/src/components/ContinuousFlow.vue`、`frontend/src/pages/WorkflowConfigPage.vue` | 统一使用“采购/委外/自制单物料详情”显示名称。 |

## Task 1: 建立只读金蝶查询契约与配置

**Files:**
- Create: `backend/app/erp/__init__.py`
- Create: `backend/app/erp/contracts.py`
- Create: `backend/app/erp/kingdee_client.py`
- Create: `backend/tests/test_erp_kingdee_client.py`
- Modify: `backend/app/config.py`

**Interfaces:**
- Produces `KingdeeClient`, `KingdeeApiError`, `SalesOrderCandidate`, `PlanOrderRecord` 和 `SupplyDocumentRecord`。
- `KingdeeClient.query_all(form_id: str, field_keys: tuple[str, ...], filter_string: str, order_string: str = "") -> list[dict[str, object]]` 返回字段名到值的字典列表。
- `KingdeeClient.find_sales_order_candidates(project_no: str) -> list[SalesOrderCandidate]` 必须返回销售订单 `FID` 和分录 ID。

- [ ] **Step 1: 写出金蝶客户端失败测试。**

```python
class KingdeeClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_query_all_reuses_login_cookie_and_paginates(self):
        transport = RecordingTransport([
            {"LoginResultType": 1},
            {"Result": [["101", "1001"]]},
            {"Result": []},
        ])
        client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        rows = await client.query_all("SAL_SaleOrder", ("FID", "FSaleOrderEntry_FEntryID"), "F_ZSNA_xmbh='P-1'")

        self.assertEqual([{"FID": "101", "FSaleOrderEntry_FEntryID": "1001"}], rows)
        self.assertEqual(1, transport.login_call_count)
        self.assertGreaterEqual(transport.query_call_count, 2)

    async def test_query_raises_business_error_when_response_status_is_not_success(self):
        client = KingdeeClient(settings=kingdee_settings(), transport=error_transport("字段不存在"))
        with self.assertRaisesRegex(KingdeeApiError, "字段不存在"):
            await client.query_all("SAL_SaleOrder", ("FID",), "")
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_kingdee_client -v`
Expected: FAIL，因为 `KingdeeClient` 与测试传输适配层尚未存在。

- [ ] **Step 3: 增加只读配置、契约和客户端。**

```python
class Settings(BaseSettings):
    kingdee_base_url: str = ""
    kingdee_acct_id: str = ""
    kingdee_username: str = ""
    kingdee_password: str = ""
    kingdee_lcid: int = 2052
    kingdee_timeout_seconds: int = 30
    kingdee_page_size: int = 100
    kingdee_max_retries: int = 2
    erp_material_sync_interval_minutes: int = 15
    erp_material_sync_scan_seconds: int = 30
```

```python
class KingdeeClient:
    async def find_sales_order_candidates(self, project_no: str) -> list[SalesOrderCandidate]: ...
    async def get_sales_order(self, fid: str, entry_id: str) -> SalesOrderCandidate | None: ...
    async def find_plan_orders(self, sales_entry_id: str, project_no: str, material_code: str) -> list[PlanOrderRecord]: ...
    async def find_supply_documents(self, plan_orders: list[PlanOrderRecord]) -> list[SupplyDocumentRecord]: ...
```

实现 `ValidateUser`、`ExecuteBillQuery`、Cookie 会话、超时、分页和 `ResponseStatus.IsSuccess`/`Errors` 校验。销售订单查询字段包含截图所列字段以及 `FID`、`FSaleOrderEntry_FEntryID`、物料编码、完成/未完成数量和单据状态。采购申请必须查询 `FApplicantId`，采购订单创建人先使用账套字段核验结果；未核验字段不得影响状态判定。

- [ ] **Step 4: 运行测试并进行静态导入检查。**

Run: `cd backend; python -m unittest tests.test_erp_kingdee_client -v; python -c "from app.erp.kingdee_client import KingdeeClient"`
Expected: 测试全部 PASS，导入不触发真实金蝶登录。

## Task 2: 创建 ERP 绑定、快照与同步运行记录的数据模型

**Files:**
- Create: `backend/app/erp/models.py`
- Create: `backend/app/db/migrations/versions/014_add_erp_order_material_sync.py`
- Create: `backend/tests/test_erp_models.py`

**Interfaces:**
- Produces `ErpOrderBinding`、`ErpOrderSnapshot`、`ErpPlanOrderSnapshot`、`ErpSupplyDocumentSnapshot`、`ErpSyncRun`。
- `ErpOrderBinding` 对每个 `orders.id` 至多一条有效绑定，包含 `sales_order_fid`、`sales_order_entry_id`、`next_sync_at`、`sync_lock_until`。
- `ErpSupplyDocumentSnapshot` 用 `external_document_id + external_entry_id` 作来源键；采购订单以采购申请快照 ID 作父级，构成前端两层展示。

- [ ] **Step 1: 写出模型约束测试。**

```python
async def test_one_order_cannot_bind_two_sales_order_entries(self):
    db.add(ErpOrderBinding(order_id=order.id, sales_order_fid="1", sales_order_entry_id="11"))
    await db.flush()
    db.add(ErpOrderBinding(order_id=order.id, sales_order_fid="2", sales_order_entry_id="22"))
    with self.assertRaises(IntegrityError):
        await db.flush()

async def test_purchase_order_snapshot_references_its_requisition_parent(self):
    requisition = ErpSupplyDocumentSnapshot(document_kind="purchase_requisition", ...)
    purchase = ErpSupplyDocumentSnapshot(document_kind="purchase_order", parent_id=requisition.id, ...)
    self.assertEqual(requisition.id, purchase.parent_id)
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_models -v`
Expected: FAIL，因为 ERP ORM 模型和表尚未定义。

- [ ] **Step 3: 编写模型与 migration。**

```python
class ErpOrderBinding(Base):
    __tablename__ = "erp_order_bindings"
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True)
    sales_order_fid = Column(String(64), nullable=False)
    sales_order_entry_id = Column(String(64), nullable=False)
    bound_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    next_sync_at = Column(DateTime, nullable=True, index=True)
    sync_lock_until = Column(DateTime, nullable=True, index=True)
```

在 migration 中创建五张表、来源键唯一索引、订单外键、父子采购单据外键与 `upgrade()/downgrade()`。使用 `Numeric` 保存数量，使用 UTC `DateTime` 保存同步/锁定时间；状态同时保存原始编码和本地展示名称。迁移不得写入或重置现有订单数据。

- [ ] **Step 4: 运行模型测试和 migration 验证。**

Run: `cd backend; python -m unittest tests.test_erp_models -v; alembic upgrade head; alembic downgrade -1; alembic upgrade head`
Expected: 模型测试 PASS，迁移能升级、降级再升级；测试环境与本地开发库均不产生重复表。

## Task 3: 实现绑定、触发式 ERP 判断与幂等流转服务

**Files:**
- Create: `backend/app/erp/service.py`
- Create: `backend/tests/test_erp_order_service.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/workflow/inquiry_stages.py`

**Interfaces:**
- Consumes `KingdeeClient` 和 Task 2 的 ORM 模型。
- Produces `bind_sales_order(db, order, actor, fid, entry_id) -> ErpOrderBinding`、`refresh_triggered_status(db, order_id, trigger) -> ErpRefreshResult`、`advance_from_erp(db, order, expected_stage, next_stage, reason) -> bool`。
- 绑定路由只允许当前节点责任人或业务管理员；开发者管理员必须得到 403。

- [ ] **Step 1: 写出绑定与流转失败测试。**

```python
async def test_multiple_candidates_require_explicit_entry_selection(self):
    gateway.find_sales_order_candidates.return_value = [candidate("1", "11"), candidate("1", "12")]
    with self.assertRaisesRegex(ValueError, "选择"):
        await service.bind_sales_order(db, order, handler, fid=None, entry_id=None)

async def test_audited_sales_order_advances_once_then_mrp_plan_advances_once(self):
    gateway.get_sales_order.return_value = candidate("1", "11", document_status="C")
    gateway.find_plan_orders.return_value = [plan_order(data_source="1")]
    await service.refresh_triggered_status(db, order.id, trigger="binding")
    await service.refresh_triggered_status(db, order.id, trigger="manual")
    self.assertEqual(PLAN_ORDER_APPROVED, order.current_stage_code)
    self.assertEqual(2, await history_count(db, order.id, action="erp_sync_transition"))

async def test_triggered_refresh_failure_keeps_current_stage_and_previous_snapshot(self):
    gateway.get_sales_order.side_effect = KingdeeApiError("超时")
    result = await service.refresh_triggered_status(db, order.id, trigger="manual")
    self.assertFalse(result.transitioned)
    self.assertEqual(ERP_ORDER_REVIEWED, order.current_stage_code)
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_order_service -v`
Expected: FAIL，因为绑定、快照和 ERP 流转服务尚未实现。

- [ ] **Step 3: 实现服务与流程规则。**

```python
async def advance_from_erp(
    db: AsyncSession,
    order: Order,
    expected_stage: str,
    next_stage: str,
    reason: str,
) -> bool:
    if order.current_stage_code != expected_stage:
        return False
    order.current_stage_code = next_stage
    order.current_node_id = get_stage(next_stage).parent_node_id
    order.status = "in_progress"
    order.version += 1
    db.add(OrderHistory(order_id=order.id, from_stage_code=expected_stage,
        to_stage_code=next_stage, action="erp_sync_transition", operator_id=None, comment=reason))
    await db.flush()
    return True
```

人工确认“已提交 ERP 订单”必须先保存绑定与 ERP 基础快照，再进入 `erp_order_reviewed`，并立即触发一次审核/MRP 读取。审核状态满足账套确认编码时推进到 `pmc_calculation_complete`；存在关联且 `FDataSource='1'` 的计划订单时推进到 `plan_order_approved`。未满足条件时停在当前 ERP 节点；用户可调用触发式刷新重试，绝不把这两个节点加入周期轮询。

将 `supply_orders_released` 的标签改为“采购/委外/自制单物料详情”，其 `status_source` 改为 ERP 自动来源、`allow_local_completion=False`；保留 `plan_order_approved` 和 `material_kitting_confirmed` 的人工完成属性。

- [ ] **Step 4: 运行服务与既有流程回归。**

Run: `cd backend; python -m unittest tests.test_erp_order_service tests.test_inquiry_workflow tests.test_order_flow_lifecycle -v`
Expected: 全部 PASS；ERP 失败、重复刷新和非授权用户均不会改变订单节点。

## Task 4: 实现物料详情同步、数量判定和后台调度

**Files:**
- Create: `backend/app/erp/scheduler.py`
- Create: `backend/tests/test_erp_material_sync.py`
- Modify: `backend/app/erp/service.py`
- Modify: `backend/app/config.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/auth/middleware.py`
- Modify: `backend/app/orders/service.py`

**Interfaces:**
- Produces `refresh_material_details(db, order_id, trigger) -> MaterialRefreshResult`、`claim_due_bindings(db, now) -> list[int]`、`run_material_sync_loop()`。
- `MaterialRefreshResult.ready_for_kitting: bool` 为 `True` 时只推进到 `material_kitting_confirmed`，不完成该人工节点。
- 进入 `supply_orders_released` 时持久化 `next_sync_at=utcnow()`；调度器以独立 `AsyncSession` 刷新，前端请求不等待金蝶。

- [ ] **Step 1: 写出供应数量和调度失败测试。**

```python
async def test_purchase_request_is_complete_only_when_children_stocked_quantity_meets_request(self):
    records = [purchase_request(qty="10"), purchase_order(parent="REQ-1", stocked_qty="6"), purchase_order(parent="REQ-1", stocked_qty="4")]
    result = await refresh_material_details(db, order.id, trigger="initial", gateway=FakeGateway(records))
    self.assertTrue(result.ready_for_kitting)

async def test_outsource_and_production_require_actual_instock_not_inventory(self):
    records = [outsource(qty="5", received_qty="5"), production(qty="8", stock_in_qty="7")]
    result = await refresh_material_details(db, order.id, trigger="periodic", gateway=FakeGateway(records))
    self.assertFalse(result.ready_for_kitting)

async def test_failed_periodic_refresh_keeps_last_snapshot_and_reschedules(self):
    gateway.find_supply_documents.side_effect = KingdeeApiError("网络失败")
    result = await refresh_material_details(db, order.id, trigger="periodic", gateway=gateway)
    self.assertEqual("failed", result.run_status)
    self.assertGreater(binding.next_sync_at, before_refresh)
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_material_sync -v`
Expected: FAIL，因为物料聚合和调度器尚未存在。

- [ ] **Step 3: 实现快照归集和数量计算。**

```python
def is_supply_item_complete(item: ErpSupplyDocumentSnapshot, children: list[ErpSupplyDocumentSnapshot]) -> bool:
    if item.document_kind == "purchase_requisition":
        return sum((child.actual_instock_qty for child in children), Decimal("0")) >= item.required_qty
    return item.actual_instock_qty >= item.required_qty
```

采购申请为父层，采购订单为子层；展示两层的创建人和状态，其中采购订单创建人作为提醒人。委外、自制各自保留单据状态、计划完工时间、数量和实际入库数量。所有下推物料完成时，调用 `advance_from_erp(..., SUPPLY_ORDERS_RELEASED, MATERIAL_KITTING_CONFIRMED, "ERP物料实际入库已满足")`；未满足时保持在物料详情节点。

实现来源关系优先、`立项号 + 物料编码` 兜底的关联策略，并在快照写入 `linkage_mode`。一个刷新运行记录覆盖一轮查询；失败记录错误文本、递增尝试次数、保留旧快照并设置下一次刷新时间。

- [ ] **Step 4: 实现调度器生命周期。**

```python
async def run_material_sync_loop() -> None:
    while True:
        try:
            async with async_session() as db:
                for order_id in await claim_due_bindings(db, datetime.utcnow()):
                    await refresh_material_details(db, order_id, trigger="periodic")
                await db.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("ERP 物料详情周期刷新失败")
        await asyncio.sleep(get_settings().erp_material_sync_scan_seconds)
```

在 `main.py` 的 startup 创建调度任务、shutdown 取消并 `gather(..., return_exceptions=True)`；与既有看板清理任务并存。完成“审批下推计划订单完成”时仅写入到期刷新标记，由调度器立即认领，不在 HTTP 请求内调用金蝶。

- [ ] **Step 5: 运行服务、调度和启动回归。**

Run: `cd backend; python -m unittest tests.test_erp_material_sync tests.test_erp_order_service -v; python -c "from app.main import app; assert app"`
Expected: 全部 PASS；导入应用不启动真实金蝶请求，调度任务可在 shutdown 时安全取消。

## Task 5: 增加 ERP HTTP 接口与后端权限保护

**Files:**
- Create: `backend/app/erp/schemas.py`
- Create: `backend/app/erp/routes.py`
- Create: `backend/tests/test_erp_routes.py`
- Create: `backend/tests/test_business_data_access.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/auth/middleware.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/dashboard/routes.py`

**Interfaces:**
- `GET /api/orders/{order_id}/erp/candidates`：按订单立项号返回候选销售订单。
- `POST /api/orders/{order_id}/erp/binding`：请求体 `{"sales_order_fid": "...", "sales_order_entry_id": "..."}`，完成绑定并触发首次状态读取。
- `POST /api/orders/{order_id}/erp/refresh-status`：只触发审核/MRP 状态读取。
- `GET /api/orders/{order_id}/erp/material-details`：返回上次成功快照、刷新状态、采购上下层、委外、自制明细和是否满足齐料条件。
- `POST /api/orders/{order_id}/erp/material-details/refresh`：为当前物料详情节点登记即时后台刷新，不同步等待金蝶。
- `require_business_data_access(current_user)` 拒绝 `developer_admin` 读取 ERP、订单、客户、金额、PMC 和看板业务数据；业务管理员和普通业务用户仍按原有订单范围规则校验。

- [ ] **Step 1: 写出接口和权限失败测试。**

```python
def test_developer_admin_cannot_read_erp_material_details(client, developer_token):
    response = client.get("/api/orders/1/erp/material-details", headers=auth(developer_token))
    assert response.status_code == 403

def test_developer_admin_cannot_read_order_list_or_dashboard(client, developer_token):
    assert client.get("/api/orders", headers=auth(developer_token)).status_code == 403
    assert client.get("/api/dashboard/overview", headers=auth(developer_token)).status_code == 403

def test_stage_handler_can_bind_selected_candidate(client, handler_token):
    response = client.post("/api/orders/1/erp/binding", json={
        "sales_order_fid": "100", "sales_order_entry_id": "1001",
    }, headers=auth(handler_token))
    assert response.status_code == 200
    assert response.json()["sales_order_entry_id"] == "1001"
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_routes -v`
Expected: FAIL，因为 ERP 路由和响应模型尚未注册。

- [ ] **Step 3: 定义 Pydantic 模型并实现路由。**

```python
class ErpBindingRequest(BaseModel):
    sales_order_fid: str = Field(min_length=1, max_length=64)
    sales_order_entry_id: str = Field(min_length=1, max_length=64)

class ErpMaterialDetailsResponse(BaseModel):
    order_id: int
    sync_status: Literal["idle", "queued", "running", "succeeded", "failed"]
    last_success_at: datetime | None
    ready_for_kitting: bool
    purchase_requests: list[PurchaseRequestDetail]
    outsource_orders: list[SupplyDocumentDetail]
    production_orders: list[SupplyDocumentDetail]
```

每条路由先加载订单并执行与订单详情同级的业务数据权限校验，再调用 ERP service。开发者管理员一律返回 403；不存在的订单返回 404；错误阶段和无选择绑定返回 409。所有响应通过 `response_model` 返回，错误使用标准 `HTTPException`。

在 `auth/middleware.py` 增加 `require_business_data_access`，并在订单列表/详情、ERP 子资源和看板业务路由的依赖中调用它；不得只在 Vue 中隐藏导航或按钮。保留当前管理员、节点责任人和普通用户的已有数据范围规则。

- [ ] **Step 4: 运行接口与既有 API 回归。**

Run: `cd backend; python -m unittest tests.test_erp_routes tests.test_inquiry_workflow tests.test_order_flow_lifecycle -v`
Expected: 全部 PASS；无权限用户无法通过直接请求读取 ERP 业务数据。

## Task 6: 完成 PMC 节点前端交互与物料详情展示

**Files:**
- Create: `frontend/src/api/erp.js`
- Create: `frontend/src/components/ErpOrderBindingPanel.vue`
- Create: `frontend/src/components/ErpMaterialDetailPanel.vue`
- Create: `frontend/src/__tests__/erp-api.spec.js`
- Create: `frontend/src/__tests__/erp-order-detail.spec.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/utils/constants.js`
- Modify: `frontend/src/components/ContinuousFlow.vue`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`

**Interfaces:**
- `getErpCandidates(orderId)`、`bindErpSalesOrder(orderId, payload)`、`refreshErpStatus(orderId)`、`getErpMaterialDetails(orderId)`、`queueErpMaterialRefresh(orderId)` 都只定义在 `src/api/erp.js`。
- `ErpOrderBindingPanel` 发出 `bound` 事件；`ErpMaterialDetailPanel` 发出 `refresh-queued` 事件。

- [ ] **Step 1: 写出 API 与前端行为失败测试。**

```javascript
it('binds the selected ERP entry through the ERP API module', async () => {
  await bindErpSalesOrder(7, { sales_order_fid: '100', sales_order_entry_id: '1001' })
  expect(mockPost).toHaveBeenCalledWith('/orders/7/erp/binding', {
    sales_order_fid: '100', sales_order_entry_id: '1001',
  })
})

it('uses the renamed supply-material detail stage and keeps kitting confirmation manual', () => {
  expect(detailSource).toContain("['supply_orders_released','采购/委外/自制单物料详情'")
  expect(detailSource).toContain('ErpMaterialDetailPanel')
  expect(detailSource).toContain('物料齐套确认')
})
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd frontend; npm test -- erp-api.spec.js erp-order-detail.spec.js`
Expected: FAIL，因为 ERP API 和页面组件尚未存在。

- [ ] **Step 3: 实现候选绑定面板。**

```vue
<n-data-table :columns="candidateColumns" :data="candidates" :row-key="row => `${row.sales_order_fid}:${row.sales_order_entry_id}`" />
<n-button :disabled="!selectedKey" :loading="binding" type="primary" @click="submitBinding">
  确认并注入 ERP 订单
</n-button>
```

候选表展示订单事业部、业务、下单时间、客户名称、客户等级、立项号、规格型号、产品类型、订单数量、业务要求交期、ERP 是否运算、审批状态。单条候选仍需用户点击确认；多条候选强制选择一条。错误提示使用后端 `detail`，成功后刷新订单与 ERP 面板。

- [ ] **Step 4: 实现物料详情面板。**

```vue
<n-data-table :columns="purchaseColumns" :data="purchaseRequests" :row-key="row => row.source_key" />
<n-collapse v-for="request in purchaseRequests" :key="request.source_key">
  <n-collapse-item :title="`${request.material_name} · 采购申请`">
    <n-data-table :columns="purchaseOrderColumns" :data="request.purchase_orders" />
  </n-collapse-item>
</n-collapse>
```

顶部显示“后台刷新中/最近成功时间/刷新异常/已满足齐料条件”。采购申请显示创建人和单据状态；采购订单显示创建人（提醒人）、单据状态、采购数量、交货日期、累计入库数量。委外和自制表均显示物料、单据状态、计划完工时间、数量、实际入库数量。点击“立即刷新”只调用登记接口并提示“已提交后台刷新”，不等待金蝶；`material_kitting_confirmed` 继续使用原有人工“完成并流转”按钮。

- [ ] **Step 5: 更新阶段标签并运行前端验证。**

Run: `cd frontend; npm test -- erp-api.spec.js erp-order-detail.spec.js continuous-flow.spec.js; npm run build`
Expected: 测试与构建全部 PASS；所有页面显示“采购/委外/自制单物料详情”，稳定编码仍为 `supply_orders_released`。

## Task 7: 完整验证、只读联调清单与一次性提交

**Files:**
- Modify: `docs/superpowers/specs/2026-09-18-erp-order-material-sync-design.md`（仅补充已完成验证结果和实际账套字段核验记录；不得写入凭据）
- Modify: 本计划涉及的实现、测试和 migration 文件

**Interfaces:**
- 交付物是可迁移、可启动、可测试的 ERP 同步模块；金蝶真实联调失败时保持本地快照和人工流程不变。

- [ ] **Step 1: 执行后端完整相关测试。**

Run: `cd backend; python -m unittest discover -s tests -p "test_erp*.py" -v; python -m unittest tests.test_inquiry_workflow tests.test_order_flow_lifecycle -v`
Expected: 全部 PASS；覆盖绑定、触发流转、供应数量、调度恢复、权限与失败保留快照。

- [ ] **Step 2: 执行迁移和容器运行验证。**

Run: `docker compose exec backend alembic upgrade head; docker compose exec backend python -c "from app.main import app; print(app.title)"; docker compose ps`
Expected: migration 成功，后端容器健康；启动与导入不因金蝶未配置而主动连接金蝶。

- [ ] **Step 3: 执行前端完整验证。**

Run: `cd frontend; npm test; npm run build`
Expected: Vitest 和生产构建全部 PASS。

- [ ] **Step 4: 按真实账套进行只读字段核验。**

依次调用登录与 `ExecuteBillQuery`，将成功/失败、可用字段名和样例脱敏结果记录在设计文档：销售订单—计划订单来源关系、计划订单下推关系、采购申请/订单创建人、委外计划完工/入库字段、生产计划完工/入库字段、审核和 MRP 状态编码。禁止调用任何写接口；字段无法确认时标记“待账套核验”，不得开启对应自动流转。

- [ ] **Step 5: 检查差异并一次性提交。**

Run: `git diff --check; git status --short; git add <仅本任务的后端、前端、测试、迁移和文档文件>; git commit -m "功能：接入 ERP 订单与物料详情同步"`
Expected: `git diff --check` 无输出；提交摘要为中文；不执行 `git push`，不混入 `docker-compose.yml`、现有 mockup 或用户未提交文档。

## 自检结果

- 规格覆盖：Task 1 覆盖金蝶只读会话和字段；Task 2 覆盖迁移/快照；Task 3 覆盖触发式绑定、审核和 MRP 流转；Task 4 覆盖首次/周期后台刷新、采购上下层、委外/自制和齐料判定；Task 5 覆盖 API/权限；Task 6 覆盖前端；Task 7 覆盖测试、容器、真实账套只读联调和一次性中文提交。
- 无占位内容：所有任务均列出文件、接口、测试、命令与预期结果；真实账套字段核验被限定为只读联调步骤，不以猜测字段驱动状态。
- 类型一致性：所有服务以 `order_id` 为入口，使用 `ErpOrderBinding` 锚定来源键；调度器只调用 `refresh_material_details`，自动流转统一调用 `advance_from_erp`。
