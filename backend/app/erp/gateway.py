"""Shared, serialized access to the Kingdee ERP client."""

import asyncio
from typing import Any


class SharedErpGateway:
    """Serialize ERP reads so one account keeps one stable server session."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self._operation_lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def find_sales_order_candidates(self, project_no: str):
        async with self._operation_lock:
            return await self._client.find_sales_order_candidates(project_no)

    async def get_sales_order(self, fid: str, entry_id: str):
        async with self._operation_lock:
            return await self._client.get_sales_order(fid, entry_id)

    async def find_plan_orders(self, sales_entry_id: str, project_no: str, material_code: str):
        async with self._operation_lock:
            return await self._client.find_plan_orders(sales_entry_id, project_no, material_code)

    async def find_supply_documents(self, plan_orders, project_numbers=()):
        async with self._operation_lock:
            return await self._client.find_supply_documents(
                plan_orders,
                project_numbers=project_numbers,
            )
