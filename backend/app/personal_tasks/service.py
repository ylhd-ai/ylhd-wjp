"""Business logic for merged system and personal tasks."""
from datetime import date, datetime

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.orders import service as order_service
from .models import PersonalTask


VALID_PRIORITIES = {"low", "normal", "high"}


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


def _clean_title(title: str) -> str:
    value = (title or "").strip()
    if not value:
        raise ValueError("事项标题不能为空")
    return value


def _manual_item(task: PersonalTask) -> dict:
    return {
        "id": task.id,
        "task_type": "manual",
        "title": task.title,
        "note": task.note,
        "due_at": task.due_at,
        "priority": task.priority,
        "status": task.status,
        "order_id": None,
        "inquiry_no": None,
        "project_no": None,
        "customer_name": None,
        "stage_name": None,
        "can_edit": task.status == "pending",
        "can_delete": True,
        "can_complete": task.status == "pending",
    }


def _system_item(task: dict) -> dict:
    return {
        "id": task["id"],
        "task_type": "system",
        "title": task["stage_name"],
        "note": f'{task.get("customer_name") or "未填写客户"} · {task.get("inquiry_no") or "无询案号"}',
        "due_at": task.get("deadline_at"),
        "priority": "high",
        "status": "pending",
        "order_id": task["order_id"],
        "inquiry_no": task.get("inquiry_no"),
        "project_no": task.get("project_no"),
        "customer_name": task.get("customer_name"),
        "stage_name": task.get("stage_name"),
        "can_edit": False,
        "can_delete": False,
        "can_complete": False,
    }


async def list_personal_tasks(db: AsyncSession, user: User) -> dict:
    system_tasks = await order_service.get_my_tasks(db, user)
    result = await db.execute(
        select(PersonalTask)
        .where(PersonalTask.owner_id == user.id)
        .order_by(
            case((PersonalTask.status == "pending", 0), else_=1),
            PersonalTask.due_at.is_(None),
            PersonalTask.due_at.asc(),
            PersonalTask.updated_at.desc(),
            PersonalTask.id.desc(),
        )
    )
    manual_tasks = list(result.scalars().all())
    items = [_system_item(task) for task in system_tasks]
    items.extend(_manual_item(task) for task in manual_tasks)
    today = date.today()
    pending = sum(item["status"] == "pending" for item in items)
    completed = sum(item["status"] == "completed" for item in items)
    today_count = sum(
        item["status"] == "pending" and item["due_at"] is not None and item["due_at"].date() == today
        for item in items
    )
    return {
        "items": items,
        "summary": {
            "total": len(items),
            "pending": pending,
            "today": today_count,
            "completed": completed,
        },
    }


async def create_manual_task(
    db: AsyncSession,
    user: User,
    *,
    title: str,
    note: str | None = None,
    due_at: datetime | None = None,
    priority: str = "normal",
) -> PersonalTask:
    title = _clean_title(title)
    if priority not in VALID_PRIORITIES:
        raise ValueError("事项优先级无效")
    task = PersonalTask(
        owner_id=user.id,
        title=title,
        note=(note or "").strip() or None,
        due_at=due_at,
        priority=priority,
        status="pending",
    )
    db.add(task)
    await db.flush()
    return task


async def _owned_task(db: AsyncSession, user: User, task_id: int) -> PersonalTask:
    task = await db.scalar(
        select(PersonalTask).where(PersonalTask.id == task_id, PersonalTask.owner_id == user.id)
    )
    if task is None:
        raise LookupError("个人事项不存在")
    return task


async def update_manual_task(db: AsyncSession, user: User, task_id: int, **changes) -> PersonalTask:
    task = await _owned_task(db, user, task_id)
    if task.status == "completed":
        raise ValueError("已完成事项不能编辑")
    if "title" in changes and changes["title"] is not None:
        task.title = _clean_title(changes["title"])
    if "note" in changes:
        task.note = (changes["note"] or "").strip() or None
    if "due_at" in changes:
        task.due_at = changes["due_at"]
    if "priority" in changes and changes["priority"] is not None:
        if changes["priority"] not in VALID_PRIORITIES:
            raise ValueError("事项优先级无效")
        task.priority = changes["priority"]
    await db.flush()
    return task


async def complete_manual_task(db: AsyncSession, user: User, task_id: int) -> PersonalTask:
    task = await _owned_task(db, user, task_id)
    task.status = "completed"
    task.completed_at = _now()
    await db.flush()
    return task


async def delete_manual_task(db: AsyncSession, user: User, task_id: int) -> None:
    task = await _owned_task(db, user, task_id)
    await db.delete(task)
    await db.flush()
