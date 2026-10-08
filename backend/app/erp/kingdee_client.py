"""Asynchronous read-only client for Kingdee K3Cloud bill queries."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from hashlib import sha1
from time import monotonic
from typing import Protocol

import httpx

from app.erp.contracts import PlanOrderRecord, SalesOrderCandidate, SupplyDocumentRecord


LOGIN_PATH = "/Kingdee.BOS.WebApi.ServicesStub.AuthService.ValidateUser.common.kdsvc"
QUERY_PATH = "/Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.ExecuteBillQuery.common.kdsvc"
VIEW_PATH = "/Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.View.common.kdsvc"

SALES_ORDER_FORM_ID = "SAL_SaleOrder"
PLAN_ORDER_FORM_ID = "PLN_PLANORDER"
PURCHASE_REQUISITION_FORM_ID = "PUR_Requisition"
PURCHASE_ORDER_FORM_ID = "PUR_PurchaseOrder"
OUTSOURCE_ORDER_FORM_ID = "SUB_SUBREQORDER"
PRODUCTION_ORDER_FORM_ID = "PRD_MO"

SALES_ORDER_FIELDS = (
    "FID",
    "FSaleOrderEntry_FEntryID",
    "FBillNo",
    "FSaleDeptId.FName",
    "FSalerId.FName",
    "FDate",
    "FCustId.FNumber",
    "FCustId.FGroup",
    "F_ZSNA_xmbh",
    "FMaterialId.FSpecification",
    "FMaterialId.FName",
    "FMaterialId.FNumber",
    "FQty",
    "FStockOutQty",
    "FRemainOutQty",
    "FDeliveryDate",
    "FISMRP",
    "FDocumentStatus",
)
PLAN_ORDER_FIELDS = (
    "FID",
    "FBillNo",
    "FSaleOrderEntryId",
    "FSaleOrderNo",
    "F_ZSNA_xmbh",
    "FMaterialId.FNumber",
    "FDataSource",
    "FDocumentStatus",
)
PLAN_ORDER_VIEW_FIELDS = (
    "OrderQty",
    "BaseOrderQty",
    "PlanStartDate",
    "PlanFinishDate",
)
PURCHASE_REQUISITION_FIELDS = (
    "FID",
    "FEntity_FEntryID",
    "FBillNo",
    "FCreateDate",
    "FDocumentStatus",
    "FApplicantId.FName",
    "FMaterialId.FNumber",
    "FMaterialId.FName",
    "F_UNW_xqdh",
    "FReqQty",
    "FArrivalDate",
)
# The purchase-order creator field must be verified against the target tenant
# before it is queried or used as a reminder recipient.
PURCHASE_ORDER_FIELDS = (
    "FID",
    "FPOOrderEntry_FEntryID",
    "FBillNo",
    "FCreateDate",
    "FDocumentStatus",
    "FMaterialId.FNumber",
    "FMaterialId.FName",
    "FQty",
    "FDeliveryDate",
    "FStockInQty",
)
OUTSOURCE_ORDER_FIELDS = (
    "FID",
    "FBillNo",
    "FCreateDate",
    "FDocumentStatus",
    "FMaterialId.FNumber",
    "FMaterialId.FName",
    "FQty",
    "FStockInQty",
    "FPlanFinishDate",
    "F_UNW_xmh",
    "FPurOrderNo",
    "FCreatorId.FName",
)
PRODUCTION_ORDER_FIELDS = (
    "FID",
    "FMOEntryID",
    "FBillNo",
    "FCreateDate",
    "FDocumentStatus",
    "FStatus",
    "FMaterialId.FNumber",
    "FMaterialId.FName",
    "FQty",
    "FStockInQuaQty",
    "FPlanFinishDate",
    "FCreatorId.FName",
)


class KingdeeSettings(Protocol):
    kingdee_base_url: str
    kingdee_acct_id: str
    kingdee_username: str
    kingdee_password: str
    kingdee_lcid: int
    kingdee_timeout_seconds: int
    kingdee_page_size: int
    kingdee_max_retries: int
    kingdee_session_reconnect_attempts: int
    kingdee_session_refresh_minutes: int
    kingdee_purchase_order_creator_field: str


class KingdeeApiError(RuntimeError):
    """Raised when Kingdee login, transport, or business validation fails."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


def is_session_expired_error(value: object) -> bool:
    message = _text(value).lower()
    return any(
        marker in message
        for marker in (
            "会话信息已丢失",
            "会话已失效",
            "登录状态已过期",
            "登录已过期",
            "请重新登录",
            "无效会话",
            "会话超时",
            "session expired",
            "session is invalid",
            "please login",
        )
    )


class KingdeeClient:
    """Read-only K3Cloud client using one cookie-preserving async session."""

    def __init__(
        self,
        settings: KingdeeSettings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._base_url = str(settings.kingdee_base_url).rstrip("/")
        self._transport = transport
        self._http = self._new_http_client()
        self._logged_in = False
        self._session_started_at: float | None = None
        self._login_lock = asyncio.Lock()

    def _new_http_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=float(self._settings.kingdee_timeout_seconds),
            transport=self._transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def query_all(
        self,
        form_id: str,
        field_keys: tuple[str, ...],
        filter_string: str,
        order_string: str = "",
    ) -> list[dict[str, object]]:
        """Query all pages and map every returned row to its requested fields."""

        if not form_id:
            raise ValueError("form_id must not be empty")
        if not field_keys:
            raise ValueError("field_keys must not be empty")

        page_size = max(int(self._settings.kingdee_page_size), 1)
        start_row = 0
        result: list[dict[str, object]] = []

        while True:
            payload = {
                "data": {
                    "FormId": form_id,
                    "FieldKeys": ",".join(field_keys),
                    "FilterString": filter_string,
                    "OrderString": order_string,
                    "TopRowCount": 0,
                    "StartRow": start_row,
                    "Limit": page_size,
                }
            }
            response = await self._post(QUERY_PATH, payload)
            rows = _query_rows(response)
            if not rows:
                break
            for row in rows:
                if len(row) != len(field_keys):
                    raise KingdeeApiError(
                        f"金蝶查询返回字段数量不匹配：期望 {len(field_keys)}，实际 {len(row)}"
                    )
                result.append(dict(zip(field_keys, row, strict=True)))
            start_row += page_size

        return result

    async def find_sales_order_candidates(
        self,
        project_no: str,
    ) -> list[SalesOrderCandidate]:
        project_no = project_no.strip()
        if not project_no:
            return []
        rows = await self.query_all(
            SALES_ORDER_FORM_ID,
            SALES_ORDER_FIELDS,
            f"F_ZSNA_xmbh={_quote(project_no)}",
            "FID ASC",
        )
        return [_sales_order_candidate(row) for row in rows]

    async def get_sales_order(
        self,
        fid: str,
        entry_id: str,
    ) -> SalesOrderCandidate | None:
        if not fid.strip() or not entry_id.strip():
            return None
        rows = await self.query_all(
            SALES_ORDER_FORM_ID,
            SALES_ORDER_FIELDS,
            (
                f"FID={_number_or_quote(fid)} and "
                f"FSaleOrderEntry_FEntryID={_number_or_quote(entry_id)}"
            ),
            "FID ASC",
        )
        return _sales_order_candidate(rows[0]) if rows else None

    async def find_plan_orders(
        self,
        sales_entry_id: str,
        project_no: str,
        material_code: str,
    ) -> list[PlanOrderRecord]:
        if sales_entry_id.strip():
            rows = await self.query_all(
                PLAN_ORDER_FORM_ID,
                PLAN_ORDER_FIELDS,
                f"FSaleOrderEntryId={_number_or_quote(sales_entry_id)}",
                "FID ASC",
            )
            if rows:
                return await self._enrich_plan_orders(rows, "sales_entry")

        if not project_no.strip() or not material_code.strip():
            return []
        rows = await self.query_all(
            PLAN_ORDER_FORM_ID,
            PLAN_ORDER_FIELDS,
            (
                f"F_ZSNA_xmbh={_quote(project_no.strip())} and "
                f"FMaterialId.FNumber={_quote(material_code.strip())}"
            ),
            "FID ASC",
        )
        return await self._enrich_plan_orders(rows, "project_material_fallback")

    async def _enrich_plan_orders(
        self,
        rows: list[dict[str, object]],
        association_method: str,
    ) -> list[PlanOrderRecord]:
        records: list[PlanOrderRecord] = []
        for row in rows:
            record = _plan_order(row, association_method)
            try:
                details = await self._view_bill(PLAN_ORDER_FORM_ID, record.fid, PLAN_ORDER_VIEW_FIELDS)
            except KingdeeApiError:
                details = {}
            quantity = details.get("OrderQty") or details.get("BaseOrderQty")
            if quantity is not None:
                record = replace(record, quantity=_text(quantity))
            records.append(record)
        return records
    async def find_supply_documents(
        self,
        plan_orders: list[PlanOrderRecord],
        project_numbers: Sequence[str] = (),
    ) -> list[SupplyDocumentRecord]:
        """Query downstream documents through plan and project-number paths."""
        normalized_projects = tuple(dict.fromkeys(
            value.strip()
            for value in (
                *project_numbers,
                *(item.project_no for item in plan_orders),
            )
            if value and value.strip()
        ))

        requisitions = await self._query_supply_form(
            PURCHASE_REQUISITION_FORM_ID,
            PURCHASE_REQUISITION_FIELDS,
            "F_UNW_xqdh",
            plan_orders,
            project_numbers=normalized_projects,
        )
        purchase_order_creator_field = _configured_field_name(
            getattr(self._settings, "kingdee_purchase_order_creator_field", "")
        )
        purchase_order_fields = (
            (*PURCHASE_ORDER_FIELDS, purchase_order_creator_field)
            if purchase_order_creator_field
            else PURCHASE_ORDER_FIELDS
        )
        purchase_orders = await self._query_supply_form(
            PURCHASE_ORDER_FORM_ID,
            purchase_order_fields,
            "F_UNW_xqdh",
            plan_orders,
            project_numbers=normalized_projects,
        )
        outsource_orders = await self._query_supply_form(
            OUTSOURCE_ORDER_FORM_ID,
            OUTSOURCE_ORDER_FIELDS,
            "F_UNW_xmh",
            plan_orders,
            project_numbers=normalized_projects,
        )
        outsource_purchase_keys = {
            (
                _text(row.get("FPurOrderNo")).strip(),
                _text(row.get("FMaterialId.FNumber")).strip(),
            )
            for row in outsource_orders
            if _text(row.get("FPurOrderNo")).strip()
        }
        purchase_orders = [
            row
            for row in purchase_orders
            if (
                _text(row.get("FBillNo")).strip(),
                _text(row.get("FMaterialId.FNumber")).strip(),
            )
            not in outsource_purchase_keys
        ]
        production_orders = await self._query_supply_form(
            PRODUCTION_ORDER_FORM_ID,
            PRODUCTION_ORDER_FIELDS,
            "F_UNW_xmbh",
            plan_orders,
            project_numbers=normalized_projects,
        )

        records = [
            *(_supply_requisition(row) for row in requisitions),
            *(_supply_purchase_order(row, purchase_order_creator_field) for row in purchase_orders),
            *(_supply_execution(row, "outsource_order") for row in outsource_orders),
            *(_supply_execution(row, "production_order") for row in production_orders),
        ]
        return _dedupe_supply_documents(records)

    async def _query_supply_form(
        self,
        form_id: str,
        fields: tuple[str, ...],
        project_field: str,
        plan_orders: list[PlanOrderRecord],
        *,
        project_numbers: Sequence[str] = (),
    ) -> list[dict[str, object]]:
        clauses = {
            (
                f"({project_field}={_quote(item.project_no)} and "
                f"FMaterialId.FNumber={_quote(item.material_code)})"
            )
            for item in plan_orders
            if item.project_no and item.material_code
        }
        clauses.update(
            f"({project_field}={_quote(project_no.strip())})"
            for project_no in project_numbers
            if project_no and project_no.strip()
        )
        if not clauses:
            return []
        return await self.query_all(
            form_id,
            fields,
            " or ".join(sorted(clauses)),
            "FID ASC",
        )

    async def _view_bill(
        self,
        form_id: str,
        fid: str,
        need_return_fields: tuple[str, ...],
    ) -> dict[str, object]:
        payload = await self._post(
            VIEW_PATH,
            {"formid": form_id, "data": {"Id": fid, "NeedReturnFields": list(need_return_fields)}},
        )
        return _view_result(payload)

    async def _ensure_login(self) -> None:
        if self._logged_in and not self._session_needs_refresh():
            return
        async with self._login_lock:
            if self._logged_in and not self._session_needs_refresh():
                return
            if self._logged_in:
                await self._replace_http_client()
            await self._login_new_session()

    def _session_needs_refresh(self) -> bool:
        if self._session_started_at is None:
            return True
        refresh_minutes = max(
            int(getattr(self._settings, "kingdee_session_refresh_minutes", 90)),
            1,
        )
        return monotonic() - self._session_started_at >= refresh_minutes * 60

    async def _replace_http_client(self) -> None:
        old_http = self._http
        self._logged_in = False
        self._session_started_at = None
        self._http = self._new_http_client()
        await old_http.aclose()

    async def _login_new_session(self) -> None:
        missing = [
            name
            for name, value in (
                ("KINGDEE_BASE_URL", self._base_url),
                ("KINGDEE_ACCT_ID", self._settings.kingdee_acct_id),
                ("KINGDEE_USERNAME", self._settings.kingdee_username),
                ("KINGDEE_PASSWORD", self._settings.kingdee_password),
            )
            if not str(value).strip()
        ]
        if missing:
            raise KingdeeApiError(f"金蝶连接配置不完整：缺少 {', '.join(missing)}")
        response = await self._post_once(
            LOGIN_PATH,
            {
                "acctid": self._settings.kingdee_acct_id,
                "username": self._settings.kingdee_username,
                "password": self._settings.kingdee_password,
                "lcid": int(self._settings.kingdee_lcid),
            },
        )
        status = _response_status(response)
        if (
            str(_nested_value(response, "LoginResultType")) != "1"
            or (status is not None and not bool(status.get("IsSuccess", False)))
        ):
            raise KingdeeApiError(_error_message(response) or "金蝶登录失败")
        self._logged_in = True
        self._session_started_at = monotonic()

    async def _reconnect_with_new_session(self) -> None:
        async with self._login_lock:
            await self._replace_http_client()
            await self._login_new_session()

    async def _post(self, path: str, payload: Mapping[str, object]) -> object:
        recovery_attempts = max(
            int(getattr(self._settings, "kingdee_session_reconnect_attempts", 2)),
            1,
        )
        try:
            await self._ensure_login()
        except KingdeeApiError as error:
            if not is_session_expired_error(error):
                raise
            await self._replace_http_client()
            await self._login_new_session()

        try:
            response = await self._post_once(path, payload)
        except KingdeeApiError as error:
            if not error.retryable:
                raise
        else:
            if not is_session_expired_error(_error_message(response)):
                return response

        for attempt in range(recovery_attempts):
            await asyncio.sleep(self._retry_delay(attempt))
            try:
                await self._reconnect_with_new_session()
            except KingdeeApiError:
                continue
            try:
                response = await self._post_once(path, payload)
            except KingdeeApiError as error:
                if not error.retryable:
                    raise
                continue
            if not is_session_expired_error(_error_message(response)):
                return response
        raise KingdeeApiError(
            f"ERP 会话重连失败（已尝试 {recovery_attempts} 次）",
            retryable=True,
        )

    async def _post_once(self, path: str, payload: Mapping[str, object]) -> object:
        attempts = max(int(self._settings.kingdee_max_retries), 0) + 1
        last_error: Exception | None = None
        url = f"{self._base_url}{path}"
        for attempt in range(attempts):
            try:
                response = await self._http.post(url, json=payload)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                if attempt + 1 == attempts:
                    break
                await asyncio.sleep(self._retry_delay(attempt))
        raise KingdeeApiError(
            f"金蝶接口请求失败：{last_error}",
            retryable=True,
        ) from last_error

    def _retry_delay(self, attempt: int) -> float:
        base = float(getattr(self._settings, "kingdee_retry_backoff_seconds", 1))
        return max(base, 0) * (2 ** attempt)


def _query_rows(payload: object) -> list[list[object]]:
    status = _response_status(payload)
    if status is not None and not bool(status.get("IsSuccess", False)):
        raise KingdeeApiError(_error_message(payload) or "金蝶查询失败")

    rows: object
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, Mapping):
        rows = payload.get("Result")
        if isinstance(rows, Mapping):
            nested_status = _response_status(rows)
            if nested_status is not None and not bool(nested_status.get("IsSuccess", False)):
                raise KingdeeApiError(_error_message(rows) or "金蝶查询失败")
            rows = rows.get("Result")
    else:
        rows = None

    if not isinstance(rows, list):
        raise KingdeeApiError("金蝶查询返回格式不正确")

    valid_rows: list[list[object]] = []
    for row in rows:
        if not isinstance(row, list):
            raise KingdeeApiError("Kingdee query row format is invalid")
        for item in row:
            item_status = _response_status(item)
            if item_status is not None and not bool(item_status.get("IsSuccess", False)):
                raise KingdeeApiError(_error_message(item) or "金蝶查询失败")
        valid_rows.append(row)
    return valid_rows


def _view_result(payload: object) -> dict[str, object]:
    status = _response_status(payload)
    if status is not None and not bool(status.get("IsSuccess", False)):
        raise KingdeeApiError(_error_message(payload) or "Kingdee plan-order detail query failed")
    result = payload.get("Result") if isinstance(payload, Mapping) else None
    if isinstance(result, Mapping):
        result = result.get("Result")
    if not isinstance(result, Mapping):
        raise KingdeeApiError("Kingdee bill detail response format is invalid")
    return dict(result)

def _sales_order_candidate(row: Mapping[str, object]) -> SalesOrderCandidate:
    return SalesOrderCandidate(
        fid=_text(row.get("FID")),
        entry_id=_text(row.get("FSaleOrderEntry_FEntryID")),
        bill_no=_text(row.get("FBillNo")),
        business_unit=_text(row.get("FSaleDeptId.FName")),
        salesperson=_text(row.get("FSalerId.FName")),
        order_date=_text(row.get("FDate")),
        customer_code=_text(row.get("FCustId.FNumber")),
        customer_name=None,
        customer_grade=_text(row.get("FCustId.FGroup")),
        project_no=_text(row.get("F_ZSNA_xmbh")),
        specification=_text(row.get("FMaterialId.FSpecification")),
        product_name=_text(row.get("FMaterialId.FName")),
        product_type=None,
        material_code=_text(row.get("FMaterialId.FNumber")),
        quantity=_text(row.get("FQty")),
        shipped_quantity=_text(row.get("FStockOutQty")),
        remaining_quantity=_text(row.get("FRemainOutQty")),
        delivery_date=_text(row.get("FDeliveryDate")),
        mrp_status=_text(row.get("FISMRP")),
        document_status=_text(row.get("FDocumentStatus")),
    )


def _plan_order(row: Mapping[str, object], association_method: str) -> PlanOrderRecord:
    return PlanOrderRecord(
        fid=_text(row.get("FID")),
        bill_no=_text(row.get("FBillNo")),
        sales_entry_id=_text(row.get("FSaleOrderEntryId")),
        sales_order_no=_text(row.get("FSaleOrderNo")),
        project_no=_text(row.get("F_ZSNA_xmbh")),
        material_code=_text(row.get("FMaterialId.FNumber")),
        quantity=_text(row.get("OrderQty") or row.get("BaseOrderQty")),
        data_source=_text(row.get("FDataSource")),
        document_status=_text(row.get("FDocumentStatus")),
        association_method=association_method,
        association_verified=association_method == "sales_entry",
    )


def _dedupe_supply_documents(records: list[SupplyDocumentRecord]) -> list[SupplyDocumentRecord]:
    """Remove duplicates caused by overlapping plan/project predicates."""
    seen: set[tuple[str, str, str, str]] = set()
    unique: list[SupplyDocumentRecord] = []
    for record in records:
        identity = (
            record.document_type,
            record.fid or record.bill_no,
            record.entry_id or "",
            record.material_code,
        )
        if identity in seen:
            continue
        seen.add(identity)
        unique.append(record)
    return unique


def _supply_requisition(row: Mapping[str, object]) -> SupplyDocumentRecord:
    return SupplyDocumentRecord(
        document_type="purchase_requisition",
        fid=_text(row.get("FID")),
        entry_id=_optional_text(row.get("FEntity_FEntryID")),
        bill_no=_text(row.get("FBillNo")),
        created_at=_text(row.get("FCreateDate")),
        document_status=_text(row.get("FDocumentStatus")),
        creator=_optional_text(row.get("FApplicantId.FName")),
        creator_field_verified=True,
        material_code=_text(row.get("FMaterialId.FNumber")),
        material_name=_text(row.get("FMaterialId.FName")),
        project_no=_text(row.get("F_UNW_xqdh")),
        requested_quantity=_optional_text(row.get("FReqQty")),
        quantity=None,
        received_quantity=None,
        expected_date=_optional_text(row.get("FArrivalDate")),
        association_method="unverified_project_material",
        association_verified=False,
        eligible_for_auto_transition=False,
    )


def _supply_purchase_order(
    row: Mapping[str, object],
    creator_field: str | None,
) -> SupplyDocumentRecord:
    return SupplyDocumentRecord(
        document_type="purchase_order",
        fid=_text(row.get("FID")),
        entry_id=_optional_text(row.get("FPOOrderEntry_FEntryID")),
        bill_no=_text(row.get("FBillNo")),
        created_at=_text(row.get("FCreateDate")),
        document_status=_text(row.get("FDocumentStatus")),
        creator=_optional_text(row.get(creator_field)) if creator_field else None,
        creator_field_verified=creator_field is not None,
        material_code=_text(row.get("FMaterialId.FNumber")),
        material_name=_text(row.get("FMaterialId.FName")),
        project_no="",
        requested_quantity=None,
        quantity=_optional_text(row.get("FQty")),
        received_quantity=_optional_text(row.get("FStockInQty")),
        expected_date=_optional_text(row.get("FDeliveryDate")),
        association_method="unverified_project_material",
        association_verified=False,
        eligible_for_auto_transition=False,
    )


def _supply_execution(
    row: Mapping[str, object],
    document_type: str,
) -> SupplyDocumentRecord:
    project_field = "F_UNW_xmh" if document_type == "outsource_order" else "F_UNW_xmbh"
    received_field = (
        "FStockInQty" if document_type == "outsource_order" else "FStockInQuaQty"
    )
    expected_field = (
        "FPlanFinishDate" if document_type == "outsource_order" else "FPlanFinishDate"
    )
    line_entry_id = _optional_text(row.get("FMOEntryID"))
    if line_entry_id == "0":
        line_entry_id = None
    return SupplyDocumentRecord(
        document_type=document_type,
        fid=_text(row.get("FID")),
        entry_id=(
            line_entry_id
            if document_type == "production_order" and line_entry_id
            else _fallback_supply_entry_id(row, document_type)
        ),
        bill_no=_text(row.get("FBillNo")),
        created_at=_text(row.get("FCreateDate")),
        document_status=_text(row.get("FDocumentStatus")),
        business_status=_optional_text(row.get("FStatus")),
        creator=_optional_text(row.get("FCreatorId.FName")),
        creator_field_verified=True,
        material_code=_text(row.get("FMaterialId.FNumber")),
        material_name=_text(row.get("FMaterialId.FName")),
        project_no=_text(row.get(project_field)),
        requested_quantity=None,
        quantity=_optional_text(row.get("FQty")),
        received_quantity=_optional_text(row.get(received_field)),
        expected_date=_optional_text(row.get(expected_field)),
        association_method="unverified_project_material",
        association_verified=False,
        eligible_for_auto_transition=False,
    )


def _fallback_supply_entry_id(row: Mapping[str, object], document_type: str) -> str:
    values = "|".join(
        _text(row.get(field))
        for field in (
            "FMaterialId.FNumber", "FQty", "FStockInQty", "FStockInQuaQty",
            "FPlanFinishDate", "FProjectNo", "F_UNW_xmbh",
        )
    )
    digest = sha1(f"{document_type}|{values}".encode("utf-8"), usedforsecurity=False).hexdigest()
    return f"fallback-{digest[:20]}"


def _configured_field_name(value: object) -> str | None:
    field_name = _optional_text(value)
    if field_name is None:
        return None
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", field_name):
        raise KingdeeApiError("Kingdee configured field name is invalid")
    return field_name

def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _number_or_quote(value: str) -> str:
    normalized = value.strip()
    return normalized if normalized.isdigit() else _quote(normalized)


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _optional_text(value: object) -> str | None:
    text = _text(value).strip()
    return text or None


def _nested_value(payload: object, key: str) -> object | None:
    if not isinstance(payload, Mapping):
        return None
    if key in payload:
        return payload[key]
    for parent in ("Result", "Data", "data"):
        nested = payload.get(parent)
        if isinstance(nested, Mapping) and key in nested:
            return nested[key]
    return None


def _response_status(payload: object) -> Mapping[str, object] | None:
    if not isinstance(payload, Mapping):
        return None
    status = payload.get("ResponseStatus")
    if isinstance(status, Mapping):
        return status
    result = payload.get("Result")
    if isinstance(result, Mapping):
        nested = result.get("ResponseStatus")
        if isinstance(nested, Mapping):
            return nested
    return None


def _error_message(payload: object) -> str:
    status = _response_status(payload)
    if status is not None:
        errors = status.get("Errors")
        if isinstance(errors, Sequence) and not isinstance(errors, (str, bytes)):
            messages = [
                _text(error.get("Message") or error.get("Detail"))
                for error in errors
                if isinstance(error, Mapping)
            ]
            combined = "；".join(message for message in messages if message)
            if combined:
                return combined
    if isinstance(payload, Mapping):
        direct = payload.get("Message") or payload.get("message")
        if direct:
            return _text(direct)
        result = payload.get("Result")
        if isinstance(result, Mapping):
            nested = result.get("Message") or result.get("message")
            if nested:
                return _text(nested)
    return ""
