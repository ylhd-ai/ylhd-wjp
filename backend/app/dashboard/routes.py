"""Dashboard API routes."""
import asyncio
import json
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db, async_session
from app.auth.middleware import BUSINESS_ROLES, require_business_user, require_business_sse_user
from app.auth.models import User
from app.dashboard import queries, schemas

router = APIRouter(prefix="/api/dashboard", tags=["????"])


@router.get("/summary", response_model=schemas.SummaryResponse)
async def get_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Get dashboard summary counts."""
    data = await queries.get_summary(db, user=current_user)
    return schemas.SummaryResponse(**data)




@router.get("/overview", response_model=schemas.OverviewResponse)
async def get_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Return the complete dashboard payload."""
    data = await queries.get_overview(db, user=current_user)
    return schemas.OverviewResponse(**data)



@router.get("/risk-orders", response_model=schemas.RiskOrderPage)
async def get_risk_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=10),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    if current_user.role not in BUSINESS_ROLES:
        return schemas.RiskOrderPage(items=[], total=0, page=page, page_size=page_size)
    data = await queries.get_risk_orders_page(db, page=page, page_size=page_size)
    return schemas.RiskOrderPage(**data)


@router.get("/recent-activity", response_model=schemas.RecentActivityPage)
async def get_recent_activity(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=10),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    if current_user.role not in BUSINESS_ROLES:
        return schemas.RecentActivityPage(items=[], total=0, page=page, page_size=page_size)
    data = await queries.get_recent_activity_page(db, page=page, page_size=page_size)
    return schemas.RecentActivityPage(**data)


@router.get("/sse/stream")
async def sse_stream(current_user: User = Depends(require_business_sse_user)):
    """SSE ???? summary ???? 10 ???."""
    async def event_generator():
        while True:
            try:
                async with async_session() as session:
                    data = await queries.get_summary(session, user=current_user)
                    payload = json.dumps(data, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
            except Exception:
                yield f"data: {json.dumps({})}\n\n"
            await asyncio.sleep(10)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/node-distribution",
    response_model=list[schemas.NodeDistribution],
)
async def get_node_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Get order count per workflow node."""
    if current_user.role not in BUSINESS_ROLES:
        return []
    data = await queries.get_node_distribution(db)
    return [schemas.NodeDistribution(**d) for d in data]


@router.get("/avg-time", response_model=list[schemas.AvgNodeTime])
async def get_avg_time(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
):
    """Get average time spent at each node."""
    if current_user.role not in BUSINESS_ROLES:
        return []
    data = await queries.get_avg_node_time(db)
    return [schemas.AvgNodeTime(**d) for d in data]
