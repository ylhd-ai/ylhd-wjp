"""Business-administrator APIs for working calendars and holiday exceptions."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.calendar_schemas import (
    CalendarBatchApply,
    CalendarExceptionCreate,
    CalendarExceptionRangeUpdate,
    CalendarExceptionOut,
    CalendarImportResult,
    WorkCalendarCreate,
    WorkCalendarOut,
    WorkCalendarUpdate,
    DepartmentIn, DepartmentOut,
)
from app.auth.middleware import require_business_admin
from app.auth.models import Department, User
from app.db.session import get_db
from app.workflow.calendar_models import WorkCalendar, WorkCalendarException, WorkCalendarImportBatch
from app.workflow.calendar_service import DEFAULT_PERIODS, encode_periods, validate_periods
from app.workflow import reminder_service

router = APIRouter(prefix="/api/admin/work-calendars", tags=["工作日历"])


def _periods_payload(periods):
    return {int(day): [{"start": start.strftime("%H:%M"), "end": end.strftime("%H:%M")} for start, end in values] for day, values in periods.items()}


def _calendar_out(row: WorkCalendar) -> WorkCalendarOut:
    from app.workflow.calendar_service import decode_periods

    return WorkCalendarOut(
        id=row.id, code=row.code, name=row.name, schedule_type=row.schedule_type,
        timezone=row.timezone, anchor_date=row.anchor_date, anchor_is_big_week=row.anchor_is_big_week,
        weekly_periods=_periods_payload(decode_periods(row.weekly_periods_json)), version=row.version,
        is_default=row.is_default, is_active=row.is_active, updated_by=row.updated_by, updated_at=row.updated_at,
    )


def _exception_out(row: WorkCalendarException) -> CalendarExceptionOut:
    periods = []
    for start, end in _decode_exception_periods(row.periods_json):
        periods.append({"start": start.strftime("%H:%M"), "end": end.strftime("%H:%M")})
    return CalendarExceptionOut(
        id=row.id, calendar_id=row.calendar_id, exception_date=row.exception_date,
        range_start_date=row.range_start_date or row.exception_date,
        range_end_date=row.range_end_date or row.exception_date,
        exception_type=row.exception_type, periods=periods, description=row.description,
        is_active=row.is_active, source=row.source, import_batch_id=row.import_batch_id,
        updated_by=row.updated_by, created_at=row.created_at, updated_at=row.updated_at,
    )


def _decode_exception_periods(value: str):
    import json
    payload = json.loads(value or "[]")
    return tuple((time.fromisoformat(item[0]), time.fromisoformat(item[1])) for item in payload)


def _date_range(start_date: date, end_date: date) -> list[date]:
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="结束日期不能早于开始日期")
    return [start_date + timedelta(days=offset) for offset in range((end_date - start_date).days + 1)]

def _exception_group_key(row: WorkCalendarException):
    return (
        row.range_start_date or row.exception_date,
        row.range_end_date or row.exception_date,
        row.exception_type,
        row.periods_json,
        row.source,
        row.description,
        row.is_active,
    )


def _group_exception_rows(rows: list[WorkCalendarException]) -> list[WorkCalendarException]:
    grouped = {}
    for row in rows:
        grouped.setdefault(_exception_group_key(row), row)
    return sorted(grouped.values(), key=lambda row: (row.range_start_date or row.exception_date, row.id))


def _periods_from_body(periods):
    def parse(value):
        return time.fromisoformat(value) if isinstance(value, str) else value
    result = {day: tuple((parse(item.start) if hasattr(item, "start") else parse(item[0]), parse(item.end) if hasattr(item, "end") else parse(item[1])) for item in values) for day, values in periods.items()}
    validate_periods(result)
    return result


def _ensure_calendar_exists(row):
    if row is None:
        raise HTTPException(status_code=404, detail="工作日历不存在")
    if not row.is_active:
        raise HTTPException(status_code=409, detail="工作日历已停用")


async def _touch_calendar_and_repair(db: AsyncSession, calendar_id: int) -> None:
    calendar = await db.get(WorkCalendar, calendar_id)
    if calendar is not None:
        calendar.version += 1
        await db.flush()
    await reminder_service.repair_working_calendar_snapshots(db)


@router.get("", response_model=list[WorkCalendarOut])
async def list_calendars(db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    del admin
    rows = (await db.execute(select(WorkCalendar).order_by(WorkCalendar.id))).scalars().all()
    return [_calendar_out(row) for row in rows]


@router.get("/departments", response_model=list[DepartmentOut])
async def list_departments(db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    del admin
    return list((await db.execute(select(Department).where(Department.is_active.is_(True)).order_by(Department.id))).scalars().all())


@router.post("/departments", response_model=DepartmentOut)
async def create_department(body: DepartmentIn, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    exists = await db.scalar(select(Department).where(Department.code == body.code))
    if exists:
        raise HTTPException(status_code=409, detail="部门编码已存在")
    if body.default_calendar_id is not None:
        _ensure_calendar_exists(await db.get(WorkCalendar, body.default_calendar_id))
    row = Department(code=body.code, name=body.name, default_calendar_id=body.default_calendar_id, is_active=body.is_active)
    db.add(row)
    await db.flush()
    return row


@router.put("/departments/{department_id}", response_model=DepartmentOut)
async def update_department(department_id: int, body: DepartmentIn, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    row = await db.get(Department, department_id)
    if row is None:
        raise HTTPException(status_code=404, detail="部门不存在")
    if body.default_calendar_id is not None:
        _ensure_calendar_exists(await db.get(WorkCalendar, body.default_calendar_id))
    duplicate = await db.scalar(select(Department).where(Department.code == body.code, Department.id != department_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="部门编码已存在")
    row.code, row.name, row.default_calendar_id, row.is_active = body.code, body.name, body.default_calendar_id, body.is_active
    await db.flush()
    return row
@router.post("", response_model=WorkCalendarOut)
async def create_calendar(body: WorkCalendarCreate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    periods = _periods_from_body(body.weekly_periods or DEFAULT_PERIODS[body.schedule_type])
    if body.schedule_type == "big_small_week" and (body.anchor_date is None or body.anchor_is_big_week is None):

        raise HTTPException(status_code=422, detail="大小周日历需要配置轮换起始日期和起始周类型")
    exists = await db.scalar(select(WorkCalendar).where(WorkCalendar.code == body.code))
    if exists:
        raise HTTPException(status_code=409, detail="工作日历编码已存在")
    if body.is_default:
        await db.execute(WorkCalendar.__table__.update().values(is_default=False))
    row = WorkCalendar(
        code=body.code, name=body.name, schedule_type=body.schedule_type, timezone=body.timezone,
        anchor_date=body.anchor_date, anchor_is_big_week=body.anchor_is_big_week,
        weekly_periods_json=encode_periods(periods), is_default=body.is_default,
        is_active=body.is_active, updated_by=admin.id,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    return _calendar_out(row)


@router.put("/{calendar_id}", response_model=WorkCalendarOut)
async def update_calendar(calendar_id: int, body: WorkCalendarUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    row = await db.get(WorkCalendar, calendar_id)
    if row is None:
        raise HTTPException(status_code=404, detail="工作日历不存在")
    periods = _periods_from_body(body.weekly_periods or DEFAULT_PERIODS[body.schedule_type])
    if body.schedule_type == "big_small_week" and (body.anchor_date is None or body.anchor_is_big_week is None):
        raise HTTPException(status_code=422, detail="大小周日历需要配置轮换起始日期和起始周类型")
    duplicate = await db.scalar(select(WorkCalendar).where(WorkCalendar.code == body.code, WorkCalendar.id != calendar_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="工作日历编码已存在")
    if body.is_default:
        await db.execute(WorkCalendar.__table__.update().where(WorkCalendar.id != calendar_id).values(is_default=False))
    row.code, row.name, row.schedule_type, row.timezone = body.code, body.name, body.schedule_type, body.timezone
    row.anchor_date, row.anchor_is_big_week = body.anchor_date, body.anchor_is_big_week
    row.weekly_periods_json, row.is_default, row.is_active = encode_periods(periods), body.is_default, body.is_active
    row.version += 1
    row.updated_by = admin.id
    await db.flush()
    await reminder_service.repair_working_calendar_snapshots(db)
    await db.refresh(row)
    return _calendar_out(row)


@router.get("/{calendar_id}/exceptions", response_model=list[CalendarExceptionOut])
async def list_exceptions(calendar_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    del admin
    _ensure_calendar_exists(await db.get(WorkCalendar, calendar_id))
    rows = (await db.execute(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar_id).order_by(WorkCalendarException.exception_date))).scalars().all()
    return [_exception_out(row) for row in _group_exception_rows(rows)]


@router.post("/{calendar_id}/exceptions", response_model=CalendarExceptionOut)
async def create_exception(calendar_id: int, body: CalendarExceptionCreate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    _ensure_calendar_exists(await db.get(WorkCalendar, calendar_id))
    periods = tuple((time.fromisoformat(item.start), time.fromisoformat(item.end)) for item in body.periods)
    validate_periods({0: periods})
    row = await db.scalar(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar_id, WorkCalendarException.exception_date == body.exception_date))
    if row is None:
        row = WorkCalendarException(calendar_id=calendar_id, exception_date=body.exception_date, range_start_date=body.exception_date, range_end_date=body.exception_date)
        db.add(row)
    else:
        row.range_start_date = row.range_start_date or body.exception_date
        row.range_end_date = row.range_end_date or body.exception_date
    row.exception_type, row.periods_json, row.source, row.description, row.is_active, row.updated_by = body.exception_type, _encode_exception_periods(periods), "manual", body.description, body.is_active, admin.id
    await db.flush()
    await _touch_calendar_and_repair(db, calendar_id)
    await db.refresh(row)
    return _exception_out(row)


@router.put("/{calendar_id}/exceptions/{exception_id}", response_model=CalendarExceptionOut)
async def update_exception(calendar_id: int, exception_id: int, body: CalendarExceptionRangeUpdate, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    row = await db.get(WorkCalendarException, exception_id)
    if row is None or row.calendar_id != calendar_id:
        raise HTTPException(status_code=404, detail="例外日期不存在")
    periods = tuple((time.fromisoformat(item.start), time.fromisoformat(item.end)) for item in body.periods)
    validate_periods({0: periods})
    exception_dates = _date_range(body.start_date, body.end_date)
    current_start = row.range_start_date or row.exception_date
    current_end = row.range_end_date or row.exception_date
    if row.range_start_date and row.range_end_date:
        group_rows = (await db.execute(select(WorkCalendarException).where(
            WorkCalendarException.calendar_id == calendar_id,
            WorkCalendarException.range_start_date == current_start,
            WorkCalendarException.range_end_date == current_end,
        ))).scalars().all()
    else:
        group_rows = [row]
    overlapping_rows = (await db.execute(select(WorkCalendarException).where(
        WorkCalendarException.calendar_id == calendar_id,
        WorkCalendarException.exception_date.in_(exception_dates),
    ))).scalars().all()
    rows_to_remove = {candidate.id: candidate for candidate in [*group_rows, *overlapping_rows]}
    for candidate in rows_to_remove.values():
        if candidate.id != row.id:
            await db.delete(candidate)
    await db.flush()
    row.exception_date = exception_dates[0]
    row.range_start_date, row.range_end_date = body.start_date, body.end_date
    row.exception_type, row.periods_json = body.exception_type, _encode_exception_periods(periods)
    row.description, row.is_active, row.source, row.updated_by = body.description, body.is_active, "manual", admin.id
    for exception_date in exception_dates[1:]:
        db.add(WorkCalendarException(
            calendar_id=calendar_id,
            exception_date=exception_date,
            range_start_date=body.start_date,
            range_end_date=body.end_date,
            exception_type=body.exception_type,
            periods_json=_encode_exception_periods(periods),
            source="manual",
            description=body.description,
            is_active=body.is_active,
            updated_by=admin.id,
        ))
    await db.flush()
    await _touch_calendar_and_repair(db, calendar_id)
    await db.refresh(row)
    return _exception_out(row)


@router.delete("/{calendar_id}/exceptions/{exception_id}", status_code=204)
async def delete_exception(calendar_id: int, exception_id: int, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    row = await db.get(WorkCalendarException, exception_id)
    if row is None or row.calendar_id != calendar_id:
        raise HTTPException(status_code=404, detail="例外日期不存在")

    group_key = _exception_group_key(row)
    rows = (await db.execute(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar_id))).scalars().all()
    for candidate in rows:
        if _exception_group_key(candidate) == group_key:
            await db.delete(candidate)
    await db.flush()
    await _touch_calendar_and_repair(db, calendar_id)


@router.post("/{calendar_id}/exceptions/batch", response_model=list[CalendarExceptionOut])
async def batch_exceptions(calendar_id: int, body: CalendarBatchApply, db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    _ensure_calendar_exists(await db.get(WorkCalendar, calendar_id))
    periods = tuple((time.fromisoformat(item.start), time.fromisoformat(item.end)) for item in body.periods)
    validate_periods({0: periods})
    exception_dates = sorted(set(body.exception_dates))
    range_start_date, range_end_date = exception_dates[0], exception_dates[-1]
    result = []
    for exception_date in exception_dates:
        row = await db.scalar(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar_id, WorkCalendarException.exception_date == exception_date))
        if row is None:
            row = WorkCalendarException(calendar_id=calendar_id, exception_date=exception_date)
            db.add(row)
        row.range_start_date, row.range_end_date = range_start_date, range_end_date
        row.exception_type, row.periods_json, row.source, row.description, row.is_active, row.updated_by = body.exception_type, _encode_exception_periods(periods), "manual", body.description, True, admin.id
        result.append(row)
    await db.flush()
    for row in result:
        await db.refresh(row)
    await _touch_calendar_and_repair(db, calendar_id)
    return [_exception_out(row) for row in result]


def _encode_exception_periods(periods) -> str:
    import json
    return json.dumps([[start.strftime("%H:%M"), end.strftime("%H:%M")] for start, end in periods], ensure_ascii=False)


def _parse_import_rows(filename: str, content: bytes):
    if filename.lower().endswith(".xlsx"):
        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise HTTPException(status_code=500, detail="服务器未安装 Excel 导入依赖") from error
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.values)
        if not values:
            return []
        headers = [str(value or "").strip() for value in values[0]]
        return [dict(zip(headers, row)) for row in values[1:] if any(value is not None for value in row)]
    text = content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


@router.post("/{calendar_id}/exceptions/import", response_model=CalendarImportResult)
async def import_exceptions(calendar_id: int, file: UploadFile = File(...), db: AsyncSession = Depends(get_db), admin: User = Depends(require_business_admin)):
    _ensure_calendar_exists(await db.get(WorkCalendar, calendar_id))
    rows = _parse_import_rows(file.filename or "calendar.csv", await file.read())
    batch = WorkCalendarImportBatch(calendar_id=calendar_id, file_name=file.filename or "calendar.csv", status="importing", imported_by=admin.id)
    db.add(batch)
    await db.flush()
    errors, imported = [], 0
    for index, raw in enumerate(rows, start=2):
        try:
            exception_date = date.fromisoformat(str(raw.get("日期") or raw.get("date")))
            exception_type = str(raw.get("类型") or raw.get("type") or "holiday")
            if exception_type not in {"holiday", "makeup_workday", "special_schedule"}:
                raise ValueError("类型无效")
            period_values = []
            for start_key, end_key in (("上午开始", "上午结束"), ("下午开始", "下午结束"), ("start", "end")):
                start, end = raw.get(start_key), raw.get(end_key)
                if start and end:
                    period_values.append((time.fromisoformat(str(start)[:5]), time.fromisoformat(str(end)[:5])))
            validate_periods({0: tuple(period_values)})
            existing = await db.scalar(select(WorkCalendarException).where(WorkCalendarException.calendar_id == calendar_id, WorkCalendarException.exception_date == exception_date))
            row = existing or WorkCalendarException(calendar_id=calendar_id, exception_date=exception_date)
            if existing is None:
                db.add(row)
            row.range_start_date = row.range_end_date = exception_date
            row.exception_type, row.periods_json, row.source = exception_type, _encode_exception_periods(period_values), "import"
            row.import_batch_id, row.description, row.updated_by, row.is_active = batch.id, str(raw.get("说明") or raw.get("description") or ""), admin.id, True
            imported += 1
        except (TypeError, ValueError, KeyError) as error:
            errors.append(f"第 {index} 行：{error}")
    batch.status, batch.error_count = ("partial" if errors and imported else "failed" if errors else "completed"), len(errors)
    await db.flush()
    if imported:
        await _touch_calendar_and_repair(db, calendar_id)
    return CalendarImportResult(batch_id=batch.id, imported=imported, errors=errors)
