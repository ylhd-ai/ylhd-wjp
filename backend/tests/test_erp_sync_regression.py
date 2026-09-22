import unittest
from types import SimpleNamespace

import httpx

from app.erp.contracts import PlanOrderRecord
from app.erp.kingdee_client import (
    KingdeeClient,
    _supply_execution,
    _supply_purchase_order,
    _supply_requisition,
)
from app.erp.routes import _sync_error


class RecordingTransport(httpx.AsyncBaseTransport):
    def __init__(self) -> None:
        self.query_payloads: list[dict[str, object]] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("ValidateUser.common.kdsvc"):
            return httpx.Response(200, json={"LoginResultType": 1}, headers={"set-cookie": "sid=test; Path=/"})
        payload = __import__("json").loads(request.content)["data"]
        self.query_payloads.append(payload)
        return httpx.Response(200, json={"Result": []})


class ErpSyncRegressionTest(unittest.IsolatedAsyncioTestCase):
    async def test_supply_queries_request_stable_entry_identifiers(self) -> None:
        transport = RecordingTransport()
        settings = SimpleNamespace(
            kingdee_base_url="http://kingdee.test/k3cloud",
            kingdee_acct_id="account",
            kingdee_username="api-user",
            kingdee_password="secret",
            kingdee_lcid=2052,
            kingdee_timeout_seconds=5,
            kingdee_page_size=100,
            kingdee_max_retries=0,
            kingdee_purchase_order_creator_field="",
        )
        client = KingdeeClient(settings=settings, transport=transport)
        try:
            await client.find_supply_documents([
                PlanOrderRecord(
                    fid="201", bill_no="PLN-201", sales_entry_id="1001",
                    sales_order_no="SO-101", project_no="P-1", material_code="MAT-1",
                    quantity="10", data_source="1", document_status="C",
                    association_method="sales_entry",
                )
            ])
        finally:
            await client.aclose()

        fields = {payload["FormId"]: payload["FieldKeys"] for payload in transport.query_payloads}
        self.assertIn("FEntity_FEntryID", fields["PUR_Requisition"])
        self.assertIn("FPOOrderEntry_FEntryID", fields["PUR_PurchaseOrder"])
        self.assertIn("FMOEntryID", fields["PRD_MO"])

    def test_supply_records_keep_line_identity(self) -> None:
        requisition = _supply_requisition({"FID": "1", "FEntity_FEntryID": "11"})
        purchase = _supply_purchase_order({"FID": "2", "FPOOrderEntry_FEntryID": "22"}, None)
        outsource = _supply_execution(
            {"FID": "3", "FMaterialId.FNumber": "MAT-1", "FQty": "5"},
            "outsource_order",
        )
        production = _supply_execution(
            {"FID": "4", "FMOEntryID": "0", "FMaterialId.FNumber": "4.11.0087", "FQty": "150.0", "FStockInQuaQty": "0.0", "FPlanFinishDate": "2026-10-15T00:00:00"},
            "production_order",
        )
        self.assertEqual("11", requisition.entry_id)
        self.assertEqual("22", purchase.entry_id)
        self.assertTrue(outsource.entry_id)
        self.assertNotEqual("0", production.entry_id)
        self.assertLessEqual(len(production.entry_id or ""), 64)
        self.assertNotEqual("0", production.entry_id)
        self.assertLessEqual(len(production.entry_id or ""), 64)

    def test_successful_sync_does_not_display_old_failure(self) -> None:
        self.assertIsNone(_sync_error(SimpleNamespace(status="success", error_message="old failure")))
        self.assertEqual("current failure", _sync_error(SimpleNamespace(status="failed", error_message="current failure")))