from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.riders import get_owned_rider
from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.models.auth import User
from app.services.dispatch import accept_offer, reject_offer

router = APIRouter(prefix="/api/dispatch", tags=["dispatch"])


@router.post("/offers/{offer_id}/accept")
async def accept_dispatch_offer(
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    assignment = await accept_offer(session, offer_id, rider.id)
    return {
        "id": str(assignment.id),
        "order_id": str(assignment.order_id),
        "rider_id": str(assignment.rider_id),
        "status": assignment.status,
    }


@router.post("/offers/{offer_id}/reject")
async def reject_dispatch_offer(
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    offer = await reject_offer(session, offer_id, rider.id)
    return {"id": str(offer.id), "status": offer.status}
