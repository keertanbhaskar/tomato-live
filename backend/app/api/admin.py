from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import APIRouter, Depends

from app.core.security import require_role
from app.db.session import get_session
from app.models.auth import Rider
from app.models.orders import DispatchAssignment, Order, Payment

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/overview")
async def overview(
    _user=Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    order_count = await session.scalar(select(func.count()).select_from(Order)) or 0
    rider_count = await session.scalar(select(func.count()).select_from(Rider)) or 0
    online_count = await session.scalar(
        select(func.count()).select_from(Rider).where(Rider.is_online.is_(True))
    ) or 0
    active_assignment_count = await session.scalar(
        select(func.count()).select_from(DispatchAssignment).where(
            DispatchAssignment.status.in_(["assigned", "picked_up"])
        )
    ) or 0
    revenue_paise = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(Payment.status == "SUCCEEDED")
    ) or 0
    return {
        "order_count": order_count,
        "rider_count": rider_count,
        "online_rider_count": online_count,
        "active_assignment_count": active_assignment_count,
        "revenue_paise": revenue_paise,
    }


@router.get("/orders")
async def list_orders(
    _user=Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    orders = (await session.scalars(select(Order).order_by(Order.created_at.desc()).limit(100))).all()
    return [
        {
            "id": str(order.id),
            "status": order.status,
            "payment_status": order.payment_status,
            "total_paise": order.total_paise,
            "created_at": order.created_at.isoformat(),
        }
        for order in orders
    ]


@router.get("/riders")
async def list_riders(
    _user=Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    riders = (await session.scalars(select(Rider))).all()
    return [
        {
            "id": str(rider.id),
            "name": rider.name,
            "capacity": rider.capacity,
            "is_online": rider.is_online,
            "latitude": rider.latitude,
            "longitude": rider.longitude,
            "last_ping_at": rider.last_ping_at.isoformat() if rider.last_ping_at else None,
        }
        for rider in riders
    ]
