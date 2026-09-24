"""Schemas for administrator-managed working calendars."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class WorkPeriod(BaseModel):
    start: str
    end: str


class WorkCalendarCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    schedule_type: str = "double_rest"
    timezone: str = "Asia/Shanghai"
    anchor_date: date | None = None
    anchor_is_big_week: bool | None = None
    weekly_periods: dict[int, list[WorkPeriod]] = Field(default_factory=dict)
    is_default: bool = False
    is_active: bool = True

    @field_validator("schedule_type")
    @classmethod
    def validate_schedule_type(cls, value: str) -> str:
        if value == "weekly":
            return "double_rest"
        if value not in {"double_rest", "single_rest", "big_small_week"}:
            raise ValueError("schedule_type 无效")
        return value


class WorkCalendarUpdate(WorkCalendarCreate):
    pass


class WorkCalendarOut(BaseModel):
    id: int
    code: str
    name: str
    schedule_type: str
    timezone: str
    anchor_date: date | None
    anchor_is_big_week: bool | None
    weekly_periods: dict[int, list[WorkPeriod]]
    version: int
    is_default: bool
    is_active: bool
    updated_by: int | None
    updated_at: datetime | None

    class Config:
        from_attributes = True


class CalendarExceptionCreate(BaseModel):
    exception_date: date
    exception_type: str = "holiday"
    periods: list[WorkPeriod] = Field(default_factory=list)
    description: str = Field(default="", max_length=255)
    is_active: bool = True

    @field_validator("exception_type")
    @classmethod
    def validate_exception_type(cls, value: str) -> str:
        if value not in {"holiday", "makeup_workday", "special_schedule"}:
            raise ValueError("exception_type 无效")
        return value


class CalendarExceptionOut(CalendarExceptionCreate):
    id: int
    calendar_id: int
    range_start_date: date | None
    range_end_date: date | None
    source: str
    import_batch_id: int | None
    updated_by: int | None
    created_at: datetime
    updated_at: datetime | None

    class Config:
        from_attributes = True


class CalendarExceptionRangeUpdate(BaseModel):
    start_date: date
    end_date: date
    exception_type: str = "holiday"
    periods: list[WorkPeriod] = Field(default_factory=list)
    description: str = Field(default="", max_length=255)
    is_active: bool = True

    @field_validator("exception_type")
    @classmethod
    def validate_exception_type(cls, value: str) -> str:
        if value not in {"holiday", "makeup_workday", "special_schedule"}:
            raise ValueError("exception_type 无效")
        return value


class CalendarBatchApply(BaseModel):
    exception_dates: list[date] = Field(min_length=1)
    exception_type: str = "holiday"
    periods: list[WorkPeriod] = Field(default_factory=list)
    description: str = Field(default="", max_length=255)


class CalendarImportResult(BaseModel):
    batch_id: int
    imported: int

class DepartmentIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    default_calendar_id: int | None = None
    is_active: bool = True


class DepartmentOut(DepartmentIn):
    id: int
    created_at: datetime | None

    class Config:
        from_attributes = True
    errors: list[str] = Field(default_factory=list)
