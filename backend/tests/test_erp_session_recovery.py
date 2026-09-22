import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx

from app.erp.kingdee_client import KingdeeApiError, KingdeeClient
from app.erp.routes import _sync_error


def kingdee_settings() -> SimpleNamespace:
    return SimpleNamespace(
        kingdee_base_url="http://kingdee.test/k3cloud",
        kingdee_acct_id="account",
        kingdee_username="api-user",
        kingdee_password="secret",
        kingdee_lcid=2052,
        kingdee_timeout_seconds=5,
        kingdee_page_size=100,
        kingdee_max_retries=0,
        kingdee_retry_backoff_seconds=0,
        kingdee_purchase_order_creator_field="",
    )


class SessionRecoveryTransport(httpx.AsyncBaseTransport):
    def __init__(self, login_results: list[dict[str, object]]) -> None:
        self.login_results = login_results
        self.login_calls = 0
        self.query_calls = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("ValidateUser.common.kdsvc"):
            self.login_calls += 1
            result = self.login_results.pop(0)
            return httpx.Response(
                200,
                json=result,
                headers={"set-cookie": f"sid=session-{self.login_calls}; Path=/"},
            )
        self.query_calls += 1
        if self.query_calls == 1:
            return httpx.Response(
                200,
                json={
                    "ResponseStatus": {
                        "IsSuccess": False,
                        "Errors": [{"Message": "会话信息已丢失，请重新登录"}],
                    }
                },
            )
        return httpx.Response(
            200,
            json={"Result": [["101"]]} if self.query_calls == 2 else {"Result": []},
        )


class TransportRetryTransport(httpx.AsyncBaseTransport):
    def __init__(self) -> None:
        self.query_calls = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("ValidateUser.common.kdsvc"):
            return httpx.Response(200, json={"LoginResultType": 1}, headers={"set-cookie": "sid=test; Path=/"})
        self.query_calls += 1
        if self.query_calls == 1:
            raise httpx.ConnectError("temporary network error", request=request)
        return httpx.Response(200, json={"Result": [["101"]]} if self.query_calls == 2 else {"Result": []})


class ErpSessionRecoveryTest(unittest.IsolatedAsyncioTestCase):
    async def test_session_expiration_relogs_in_and_replays_query_once(self) -> None:
        transport = SessionRecoveryTransport([{"LoginResultType": 1}, {"LoginResultType": 1}])
        settings = kingdee_settings()
        settings.kingdee_retry_backoff_seconds = 1
        client = KingdeeClient(settings=settings, transport=transport)
        try:
            with patch("app.erp.kingdee_client.asyncio.sleep", new_callable=AsyncMock) as sleep:
                rows = await client.query_all("SAL_SaleOrder", ("FID",), "FID='101'")
                sleep.assert_awaited_once_with(1)
        finally:
            await client.aclose()

        self.assertEqual([{"FID": "101"}], rows)
        self.assertEqual(2, transport.login_calls)
        self.assertEqual(3, transport.query_calls)

    async def test_transport_retry_waits_before_replaying_the_request(self) -> None:
        transport = TransportRetryTransport()
        settings = kingdee_settings()
        settings.kingdee_max_retries = 1
        settings.kingdee_retry_backoff_seconds = 1
        client = KingdeeClient(settings=settings, transport=transport)
        try:
            with patch("app.erp.kingdee_client.asyncio.sleep", new_callable=AsyncMock) as sleep:
                rows = await client.query_all("SAL_SaleOrder", ("FID",), "FID='101'")
                sleep.assert_awaited_once_with(1)
        finally:
            await client.aclose()

        self.assertEqual([{"FID": "101"}], rows)

    async def test_failed_relogin_raises_after_one_recovery_attempt(self) -> None:
        transport = SessionRecoveryTransport([{"LoginResultType": 1}, {"LoginResultType": 0}])
        client = KingdeeClient(settings=kingdee_settings(), transport=transport)
        try:
            with self.assertRaises(KingdeeApiError):
                await client.query_all("SAL_SaleOrder", ("FID",), "FID='101'")
        finally:
            await client.aclose()

        self.assertEqual(2, transport.login_calls)
        self.assertEqual(1, transport.query_calls)

    def test_session_error_is_safe_for_order_detail_users(self) -> None:
        error = SimpleNamespace(
            status="failed",
            error_message="会话信息已丢失，请重新登录",
        )
        self.assertEqual("ERP 正在重新连接，系统将自动重试", _sync_error(error))


if __name__ == "__main__":
    unittest.main()
