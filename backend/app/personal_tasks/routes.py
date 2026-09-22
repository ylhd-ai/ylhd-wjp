"""Personal task API routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import require_business_user
from app.auth.models import User
from app.db.session import get_db
from . import schemas, service


router = APIRouter(prefix="/api/tasks", tags=["个人代办"])


def _item_response(item: dict) -> schemas.PersonalTaskItem:
    return schemas.PersonalTaskItem.model_validate(item)


@router.get("", response_model=schemas.PersonalTaskListResponse)
async def list_tasks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    result = await service.list_personal_tasks(db, current_user)
    return schemas.PersonalTaskListResponse(
        items=[_item_response(item) for item in result["items"]],
        summary=result["summary"],
    )


@router.post("/manual", response_model=schemas.ManualTaskResponse, status_code=201)
async def create_manual_task(
    body: schemas.ManualTaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    try:
        task = await service.create_manual_task(db, current_user, **body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _item_response(service._manual_item(task))


@router.patch("/manual/{task_id}", response_model=schemas.ManualTaskResponse)
async def update_manual_task(
    task_id: int,
    body: schemas.ManualTaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    try:
        task = await service.update_manual_task(
            db, current_user, task_id, **body.model_dump(exclude_unset=True)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _item_response(service._manual_item(task))


@router.post("/manual/{task_id}/complete", response_model=schemas.ManualTaskResponse)
async def complete_manual_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    try:
        task = await service.complete_manual_task(db, current_user, task_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _item_response(service._manual_item(task))


@router.delete("/manual/{task_id}", status_code=204)
async def delete_manual_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    try:
        await service.delete_manual_task(db, current_user, task_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
