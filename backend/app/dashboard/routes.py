"""Dashboard API routes."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.auth.middleware import get_current_user
from app.auth.models import User
from app.dashboard import queries, schemas

router = APIRouter(prefix="/api/dashboard", tags=["数据看板"])


@router.get("/summary", response_model=schemas.SummaryResponse)
async def get_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get dashboard summary counts."""
    data = await queries.get_summary(db)
    return schemas.SummaryResponse(**data)


@router.get(
    "/node-distribution",
    response_model=list[schemas.NodeDistribution],
)
async def get_node_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get order count per workflow node."""
    data = await queries.get_node_distribution(db)
    return [schemas.NodeDistribution(**d) for d in data]


@router.get("/avg-time", response_model=list[schemas.AvgNodeTime])
async def get_avg_time(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get average time spent at each node."""
    data = await queries.get_avg_node_time(db)
    return [schemas.AvgNodeTime(**d) for d in data]