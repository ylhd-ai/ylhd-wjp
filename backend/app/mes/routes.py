"""Order-scoped read-only MES detail endpoint."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import require_business_user
from app.auth.models import User
from app.db.session import get_db
from app.orders.routes import _get_order_detail_access
from . import service
from .schemas import MesDetailOut

router = APIRouter(prefix="/api/orders", tags=["MES 生产制造"])


@router.get("/{order_id}/mes/detail", response_model=MesDetailOut)
async def get_mes_detail(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_business_user),
) -> MesDetailOut:
    await _get_order_detail_access(db, order_id, current_user)
    return await service.get_mes_detail(db, order_id)
