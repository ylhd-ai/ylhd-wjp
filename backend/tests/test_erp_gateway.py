import asyncio
import unittest
from types import SimpleNamespace


class BlockingClient:
    def __init__(self) -> None:
        self.active_calls = 0
        self.max_active_calls = 0
        self.first_call_started = asyncio.Event()
        self.release_first_call = asyncio.Event()

    async def get_sales_order(self, fid: str, entry_id: str) -> tuple[str, str]:
        self.active_calls += 1
        self.max_active_calls = max(self.max_active_calls, self.active_calls)
        if not self.first_call_started.is_set():
            self.first_call_started.set()
            await self.release_first_call.wait()
        self.active_calls -= 1
        return fid, entry_id


class SharedErpGatewayTest(unittest.IsolatedAsyncioTestCase):
    async def test_serializes_concurrent_calls_through_one_client(self) -> None:
        from app.erp.gateway import SharedErpGateway

        client = BlockingClient()
        gateway = SharedErpGateway(client)
        first = asyncio.create_task(gateway.get_sales_order("100", "1001"))
        await client.first_call_started.wait()
        second = asyncio.create_task(gateway.get_sales_order("200", "2001"))
        await asyncio.sleep(0)

        self.assertEqual(1, client.max_active_calls)
        client.release_first_call.set()
        self.assertEqual(("100", "1001"), await first)
        self.assertEqual(("200", "2001"), await second)
        self.assertEqual(1, client.max_active_calls)

    async def test_route_dependency_returns_the_application_shared_gateway(self) -> None:
        from app.erp.gateway import SharedErpGateway
        from app.erp.routes import get_erp_gateway

        gateway = SharedErpGateway(BlockingClient())
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(erp_gateway=gateway)))

        self.assertIs(gateway, get_erp_gateway(request))
