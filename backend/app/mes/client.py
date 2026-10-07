"""Small async, read-only client for the LightMES open API."""
from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from .schemas import MesProgress, MesProgressPage, MesRoute, MesRouteStep, MesWorkorder


class MesApiError(RuntimeError):
    """MES rejected a request or returned an invalid response."""


def _value(item: dict[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if name in item and item[name] is not None:
            return item[name]
    return default




MES_WORKORDER_STATUS_LABELS = {
    "1": "未完工",
    "3": "已完工",
    "9": "已结案",
}


def _mes_status(value: Any, explicit_label: Any = None) -> tuple[str | None, str]:
    code = None if value is None or value == "" else str(value).strip()
    label = str(explicit_label or "").strip()
    if label in {"未完工", "已完工", "已结案"}:
        return code, label
    if code in MES_WORKORDER_STATUS_LABELS:
        return code, MES_WORKORDER_STATUS_LABELS[code]
    if code in {"未完工", "已完工", "已结案"}:
        return code, code
    return code, "未知"


def _mes_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        return datetime.fromtimestamp(float(value) / 1000, UTC).replace(tzinfo=None)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(UTC).replace(tzinfo=None) if parsed.tzinfo else parsed


class MesClient:
    PREFIX = "/lightmesapi/open"

    def __init__(self, settings: Any, *, http: Any | None = None, timeout_seconds: float = 20) -> None:
        self.settings = settings
        self._http = http or httpx.AsyncClient(timeout=timeout_seconds)
        self._owns_http = http is None
        self._rate_lock = asyncio.Lock()
        self._last_request = 0.0

    async def __aenter__(self) -> "MesClient":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def _throttle(self) -> None:
        qps = max(1, int(getattr(self.settings, "mes_qps_limit", 10)))
        interval = 1 / qps
        async with self._rate_lock:
            delay = interval - (time.monotonic() - self._last_request)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request = time.monotonic()

    def _url(self, path: str) -> str:
        return f"{str(self.settings.mes_base_url).rstrip('/')}{self.PREFIX}/{path.lstrip('/')}"

    async def _post(self, path: str, payload: dict[str, Any]) -> Any:
        await self._throttle()
        headers = {
            "Content-Type": "application/json",
            "AccessKeyId": str(getattr(self.settings, "mes_access_key_id", "")),
            "AccessKeySecret": str(getattr(self.settings, "mes_access_key_secret", "")),
        }
        try:
            response = await self._http.post(self._url(path), json=payload, headers=headers)
            response.raise_for_status()
            body = response.json()
        except MesApiError:
            raise
        except Exception as exc:
            raise MesApiError(f"MES request failed: {exc}") from exc
        if isinstance(body, dict) and (body.get("success") is False or str(body.get("code", "")).lower() in {"error", "fail", "failed"}):
            raise MesApiError(str(body.get("message") or body.get("msg") or "MES returned an error"))
        if isinstance(body, dict) and "data" in body:
            return body["data"]
        return body

    async def filter_workorders(self, payload: dict[str, Any]) -> list[MesWorkorder]:
        data = await self._post("workorderController/filterWorkorder", payload)
        if isinstance(data, dict):
            data = data.get("records") or data.get("list") or data.get("rows") or data.get("data") or []
        result = []
        for item in data or []:
            if not isinstance(item, dict):
                continue
            result.append(MesWorkorder(
                workorder_no=str(_value(item, "workorderNo", "workorder_no", "woNo", default="")),
                woid=None if _value(item, "woid", "woId") is None else str(_value(item, "woid", "woId")),
                mtid=None if _value(item, "mtid", "mTid") is None else str(_value(item, "mtid", "mTid")),
                route_id=None if _value(item, "rid", "routeId", "route_id") is None else str(_value(item, "rid", "routeId", "route_id")),
                status_code=_mes_status(_value(item, "status", "workorderStatus", "workorder_status"), _value(item, "statusName", "statusDesc", "statusText", "status_name"))[0],
                status_label=_mes_status(_value(item, "status", "workorderStatus", "workorder_status"), _value(item, "statusName", "statusDesc", "statusText", "status_name"))[1],
                material_code=_value(item, "materialNo", "materialCode", "material_code"),
                material_name=_value(item, "materialName", "materialDesc", "material_name"),
                plan_qty=_value(item, "planQty", "quantity", "qty"),
                start_time=_mes_datetime(_value(item, "startTime", "start_time")),
                end_time=_mes_datetime(_value(item, "endTime", "end_time")), raw=item,
            ))
        return result

    async def get_route(self, mtid: str, route_id: str | None = None) -> MesRoute:
        data = await self._post("material/queryCraftHoursDetails", {"mtid": mtid})
        if isinstance(data, dict):
            data = data.get("records") or data.get("list") or data.get("rows") or data.get("data") or []
        route_records = [item for item in list(data or []) if isinstance(item, dict)]
        selected_route = None
        if route_id:
            selected_route = next(
                (item for item in route_records
                 if str(_value(item, "rid", "routeId", "route_id", default="")) == str(route_id)),
                None,
            )
        if selected_route is None and route_records:
            selected_route = route_records[0]
        records = []
        selected_route_id = None
        if selected_route is not None:
            selected_route_id = _value(selected_route, "rid", "routeId", "route_id")
            records = _value(selected_route, "routingsProcedureMsgList", "routings_procedure_msg_list", default=[]) or []
        if not records:
            records = route_records if route_records else list(data or [])
        steps = []
        for index, item in enumerate(records, 1):
            if not isinstance(item, dict):
                continue
            order = int(_value(item, "procedureOrder", "procedure_order", "order", default=index) or index)
            name = str(_value(item, "procedureName", "procedure_name", "craftName", "name", default="Unnamed procedure"))
            steps.append(MesRouteStep(procedure_order=order, procedure_name=name, raw=item))
        steps.sort(key=lambda step: step.procedure_order)
        return MesRoute(mtid=str(mtid), route_id=None if selected_route_id is None else str(selected_route_id), steps=steps, raw=data)

    async def get_production_progress(self, start_time: datetime, end_time: datetime, page_num: int, page_size: int) -> MesProgressPage:
        if end_time < start_time:
            raise ValueError("end_time must not be before start_time")
        max_hours = min(int(getattr(self.settings, "mes_time_window_hours", 48)), 48)
        if (end_time - start_time).total_seconds() > max_hours * 3600:
            raise ValueError(f"MES time window cannot exceed {max_hours} hours")
        data = await self._post("workorderController/selectProductionBackParamsByTime", {
            "startTime": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "endTime": end_time.strftime("%Y-%m-%d %H:%M:%S"),
            "pageNum": page_num, "pageSize": page_size,
        })
        has_more = False
        if isinstance(data, dict):
            has_more = bool(data.get("hasNext") or data.get("has_more"))
            data = data.get("records") or data.get("list") or data.get("rows") or data.get("data") or []
        items = []
        for item in data or []:
            if not isinstance(item, dict):
                continue
            items.append(MesProgress(
                workorder_no=str(_value(item, "workorderNo", "workorder_no", default="")),
                wopid=str(_value(item, "wopid", "wopId", "id", default="")),
                procedure_order=_value(item, "procedureOrder", "procedure_order"),
                procedure_name=_value(item, "procedureName", "procedure_name"),
                plan_qty=_value(item, "planQty", "plan_qty"), arranged_qty=_value(item, "arrangedQty", "arranged_qty"),
                completed_qty=_value(item, "completedQty", "completed_qty"), pending_qty=_value(item, "pendingQty", "pending_qty"), raw=item,
            ))
        return MesProgressPage(items=items, page_num=page_num, page_size=page_size, has_more=has_more or len(items) >= page_size)
