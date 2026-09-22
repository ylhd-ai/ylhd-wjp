import json
import os
import tempfile
import unittest
from types import SimpleNamespace

import httpx

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from app.erp.contracts import PlanOrderRecord
from app.erp.kingdee_client import KingdeeApiError, KingdeeClient
from app.config import Settings


def kingdee_settings(**overrides: object) -> SimpleNamespace:
    values = {
        "kingdee_base_url": "http://kingdee.test/k3cloud",
        "kingdee_acct_id": "account",
        "kingdee_username": "api-user",
        "kingdee_password": "secret",
        "kingdee_lcid": 2052,
        "kingdee_timeout_seconds": 5,
        "kingdee_page_size": 100,
        "kingdee_max_retries": 0,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class RecordingTransport(httpx.AsyncBaseTransport):
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self.responses = responses
        self.login_call_count = 0
        self.query_call_count = 0
        self.query_payloads: list[dict[str, object]] = []
        self.view_payloads: list[dict[str, object]] = []
        self.query_cookies: list[str | None] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("ValidateUser.common.kdsvc"):
            self.login_call_count += 1
            payload = self.responses.pop(0)
            return httpx.Response(200, json=payload, headers={"set-cookie": "sid=erp-session; Path=/"})

        if request.url.path.endswith("View.common.kdsvc"):
            self.view_payloads.append(json.loads(request.content))
            return httpx.Response(200, json=self.responses.pop(0))

        self.query_call_count += 1
        self.query_cookies.append(request.headers.get("cookie"))
        self.query_payloads.append(json.loads(request.content)["data"])
        return httpx.Response(200, json=self.responses.pop(0))


class KingdeeClientTest(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self) -> None:
        client = getattr(self, "client", None)
        if client is not None:
            await client.aclose()

    async def test_query_all_reuses_login_cookie_and_paginates(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": [["101", "1001"]]},
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        rows = await self.client.query_all(
            "SAL_SaleOrder",
            ("FID", "FSaleOrderEntry_FEntryID"),
            "F_ZSNA_xmbh='P-1'",
        )

        self.assertEqual([{"FID": "101", "FSaleOrderEntry_FEntryID": "1001"}], rows)
        self.assertEqual(1, transport.login_call_count)
        self.assertEqual(2, transport.query_call_count)
        self.assertEqual(["sid=erp-session", "sid=erp-session"], transport.query_cookies)
        self.assertEqual(0, transport.query_payloads[0]["StartRow"])
        self.assertEqual(100, transport.query_payloads[1]["StartRow"])

    async def test_query_raises_business_error_when_response_status_is_not_success(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {
                    "Result": {
                        "ResponseStatus": {
                            "IsSuccess": False,
                            "Errors": [{"Message": "字段不存在"}],
                        }
                    }
                },
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        with self.assertRaisesRegex(KingdeeApiError, "字段不存在"):
            await self.client.query_all("SAL_SaleOrder", ("FID",), "")

    async def test_query_raises_login_error_before_querying(self) -> None:
        transport = RecordingTransport(
            [{"LoginResultType": 0, "Message": "账号或密码错误"}]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        with self.assertRaisesRegex(KingdeeApiError, "账号或密码错误"):
            await self.client.query_all("SAL_SaleOrder", ("FID",), "")

        self.assertEqual(0, transport.query_call_count)

    async def test_login_rejects_unsuccessful_business_response(self) -> None:
        transport = RecordingTransport(
            [
                {
                    "LoginResultType": 1,
                    "ResponseStatus": {
                        "IsSuccess": False,
                        "Errors": [{"Message": "租户已停用"}],
                    },
                },
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        with self.assertRaisesRegex(KingdeeApiError, "租户已停用"):
            await self.client.query_all("SAL_SaleOrder", ("FID",), "")

        self.assertEqual(0, transport.query_call_count)

    async def test_query_rejects_malformed_rows_instead_of_silently_skipping_them(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": [["101"], {"unexpected": "row"}]},
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        with self.assertRaisesRegex(KingdeeApiError, "row format"):
            await self.client.query_all("SAL_SaleOrder", ("FID",), "")

    async def test_find_sales_order_candidates_returns_binding_keys_and_erp_fields(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {
                    "Result": [
                        [
                            "101", "1001", "SO-101", "民用部", "张三", "2026-09-18",
                            "CUS001", "A", "P-1", "规格A", "整机", "MAT-1", "10", "3",
                            "7", "2026-10-01", "1", "C",
                        ]
                    ]
                },
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        candidates = await self.client.find_sales_order_candidates("P-1")

        self.assertEqual(1, len(candidates))
        candidate = candidates[0]
        self.assertEqual("101", candidate.fid)
        self.assertEqual("1001", candidate.entry_id)
        self.assertEqual("MAT-1", candidate.material_code)
        self.assertEqual("CUS001", candidate.customer_code)
        self.assertIsNone(candidate.customer_name)
        self.assertEqual("整机", candidate.product_name)
        self.assertIsNone(candidate.product_type)
        self.assertEqual("3", candidate.shipped_quantity)
        self.assertEqual("7", candidate.remaining_quantity)
        self.assertEqual("C", candidate.document_status)
        self.assertIn("F_ZSNA_xmbh='P-1'", transport.query_payloads[0]["FilterString"])

    async def test_find_plan_orders_falls_back_to_project_and_material_when_sales_entry_has_no_result(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": []},
                {
                    "Result": [
                        ["201", "PLN-201", "1001", "SO-101", "P-1", "MAT-1", "1", "C"]
                    ]
                },
                {"Result": []},
                {
                    "Result": {
                        "ResponseStatus": {"IsSuccess": True},
                        "Result": {"Id": 201, "OrderQty": 10},
                    }
                },
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        records = await self.client.find_plan_orders("1001", "P-1", "MAT-1")

        self.assertEqual(1, len(records))
        self.assertEqual("201", records[0].fid)
        self.assertIsNone(records[0].entry_id)
        self.assertFalse(records[0].association_verified)
        self.assertEqual("project_material_fallback", records[0].association_method)
        self.assertIn("FSaleOrderEntryId=1001", transport.query_payloads[0]["FilterString"])
        self.assertIn("F_ZSNA_xmbh='P-1'", transport.query_payloads[1]["FilterString"])

    async def test_plan_order_direct_sales_entry_match_is_verified(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {
                    "Result": [
                        ["201", "PLN-201", "1001", "SO-101", "P-1", "MAT-1", "1", "C"]
                    ]
                },
                {"Result": []},
                {
                    "Result": {
                        "ResponseStatus": {"IsSuccess": True},
                        "Result": {"Id": 201, "OrderQty": 10},
                    }
                },
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        records = await self.client.find_plan_orders("1001", "P-1", "MAT-1")

        self.assertEqual(1, len(records))
        self.assertEqual("sales_entry", records[0].association_method)
        self.assertTrue(records[0].association_verified)
    async def test_plan_order_reads_order_quantity_from_view_detail(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": [["201", "PLN-201", "1001", "SO-101", "P-1", "MAT-1", "1", "C"]]},
                {"Result": []},
                {
                    "Result": {
                        "ResponseStatus": {"IsSuccess": True},
                        "Result": {
                            "Id": 201,
                            "OrderQty": 10,
                            "BaseOrderQty": 10,
                            "PlanStartDate": "2026-09-20",
                            "PlanFinishDate": "2026-09-25",
                        },
                    }
                },
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        records = await self.client.find_plan_orders("1001", "P-1", "MAT-1")

        self.assertEqual("10", records[0].quantity)
        self.assertEqual("201", transport.view_payloads[0]["data"]["Id"])
        self.assertNotIn("FQty", transport.query_payloads[0]["FieldKeys"])

    async def test_get_sales_order_returns_none_when_the_bound_entry_is_missing(self) -> None:
        transport = RecordingTransport([{"LoginResultType": 1}, {"Result": []}])
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)

        candidate = await self.client.get_sales_order("101", "1001")

        self.assertIsNone(candidate)
        self.assertIn("FID=101", transport.query_payloads[0]["FilterString"])
        self.assertIn("FSaleOrderEntry_FEntryID=1001", transport.query_payloads[0]["FilterString"])

    async def test_find_supply_documents_returns_status_and_creator_contracts(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": [["301", "REQ-301", "2026-09-18", "C", "申请人A", "MAT-1", "物料A", "P-1", "10", "2026-10-01"]]},
                {"Result": []},
                {"Result": [["401", "PO-401", "2026-09-19", "C", "MAT-1", "物料A", "10", "2026-10-02", "10"]]},
                {"Result": []},
                {"Result": [["501", "SUB-501", "2026-09-19", "C", "MAT-1", "物料A", "5", "5", "2026-10-03"]]},
                {"Result": []},
                {"Result": [["601", "MO-601", "2026-09-19", "C", "MAT-1", "物料A", "8", "7", "2026-10-04"]]},
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(settings=kingdee_settings(), transport=transport)
        plan_order = PlanOrderRecord(
            fid="201",
            bill_no="PLN-201",
            sales_entry_id="1001",
            sales_order_no="SO-101",
            project_no="P-1",
            material_code="MAT-1",
            quantity="10",
            data_source="1",
            document_status="C",
            association_method="sales_entry",
        )

        documents = await self.client.find_supply_documents([plan_order])

        self.assertEqual(
            ["purchase_requisition", "purchase_order", "outsource_order", "production_order"],
            [record.document_type for record in documents],
        )
        requisition, purchase_order, outsource_order, production_order = documents
        self.assertEqual("申请人A", requisition.creator)
        self.assertTrue(requisition.creator_field_verified)
        self.assertIsNone(purchase_order.creator)
        self.assertFalse(purchase_order.creator_field_verified)
        self.assertIsNone(purchase_order.entry_id)
        self.assertIsNone(purchase_order.parent_document_id)
        self.assertIsNone(purchase_order.parent_entry_id)
        self.assertFalse(purchase_order.association_verified)
        self.assertFalse(purchase_order.eligible_for_auto_transition)
        self.assertEqual("C", outsource_order.document_status)
        self.assertEqual("7", production_order.received_quantity)
        requisition_query = next(payload for payload in transport.query_payloads if payload["FormId"] == "PUR_Requisition")
        purchase_query = next(payload for payload in transport.query_payloads if payload["FormId"] == "PUR_PurchaseOrder")
        outsource_query = next(payload for payload in transport.query_payloads if payload["FormId"] == "SUB_SUBREQORDER")
        self.assertIn("FApplicantId", requisition_query["FieldKeys"])
        self.assertNotIn("FCreatorId", purchase_query["FieldKeys"])
        self.assertIn("FStockInQty", outsource_query["FieldKeys"])
        self.assertIn("FPlanFinishDate", outsource_query["FieldKeys"])
        self.assertNotIn("FReceiveQty", outsource_query["FieldKeys"])
        self.assertIn("FProjectNo", outsource_query["FilterString"])
        self.assertNotIn("F_UNW_xmbh", outsource_query["FilterString"])

    async def test_purchase_order_creator_uses_only_the_explicitly_configured_field(self) -> None:
        transport = RecordingTransport(
            [
                {"LoginResultType": 1},
                {"Result": []},
                {
                    "Result": [
                        [
                            "401", "PO-401", "2026-09-19", "C", "MAT-1", "物料A",
                            "10", "2026-10-02", "10", "采购员A",
                        ]
                    ]
                },
                {"Result": []},
                {"Result": []},
                {"Result": []},
            ]
        )
        self.client = KingdeeClient(
            settings=kingdee_settings(kingdee_purchase_order_creator_field="FCreatorId.FName"),
            transport=transport,
        )
        plan_order = PlanOrderRecord(
            fid="201", bill_no="PLN-201", sales_entry_id="1001", sales_order_no="SO-101",
            project_no="P-1", material_code="MAT-1", quantity="10", data_source="1",
            document_status="C", association_method="sales_entry", association_verified=True,
        )

        documents = await self.client.find_supply_documents([plan_order])

        purchase_order = next(record for record in documents if record.document_type == "purchase_order")
        self.assertEqual("采购员A", purchase_order.creator)
        self.assertTrue(purchase_order.creator_field_verified)
        purchase_query = next(
            payload for payload in transport.query_payloads if payload["FormId"] == "PUR_PurchaseOrder"
        )
        self.assertIn("FCreatorId.FName", purchase_query["FieldKeys"])
class isolate_kingdee_env:
    """Temporarily remove ambient KINGDEE_* variables so tests assert configuration in isolation."""

    def __enter__(self):
        self._saved = {k: v for k in list(os.environ) if k.upper().startswith("KINGDEE") for v in [os.environ[k]]}
        for key in self._saved:
            os.environ.pop(key, None)
        return self

    def __exit__(self, *exc_info):
        os.environ.update(self._saved)
        return False


class RootEnvSettingsTest(unittest.TestCase):
    def test_root_environment_allows_docker_only_variables(self) -> None:
        with isolate_kingdee_env():
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as env_file:
                env_file.write("MYSQL_PASSWORD=local-only\nKINGDEE_USERNAME=reader\n")
                env_path = env_file.name
            try:
                settings = Settings(_env_file=env_path)
            finally:
                os.unlink(env_path)

        self.assertEqual("reader", settings.kingdee_username)

class ErpSettingsTest(unittest.TestCase):
    def test_kingdee_and_material_sync_defaults_are_read_only_safe(self) -> None:
        with isolate_kingdee_env():
            settings = Settings(_env_file=None)

        self.assertEqual("", settings.kingdee_base_url)
        self.assertEqual("", settings.kingdee_acct_id)
        self.assertEqual("", settings.kingdee_username)
        self.assertEqual("", settings.kingdee_password)
        self.assertEqual(2052, settings.kingdee_lcid)
        self.assertEqual(30, settings.kingdee_timeout_seconds)
        self.assertEqual(100, settings.kingdee_page_size)
        self.assertEqual(2, settings.kingdee_max_retries)
        self.assertEqual("FCreatorId.FName", settings.kingdee_purchase_order_creator_field)
        self.assertEqual(15, settings.erp_material_sync_interval_minutes)
        self.assertEqual(30, settings.erp_material_sync_scan_seconds)
