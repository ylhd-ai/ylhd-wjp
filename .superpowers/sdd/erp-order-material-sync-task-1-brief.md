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
