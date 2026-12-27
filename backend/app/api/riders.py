from datetime import datetime, timezone
import json
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.redis import get_redis
from app.db.session import get_session
from app.models.auth import Rider, User
from app.models.orders import DispatchAssignment, Order, RiderLocation, RiderOffer
from app.services.dispatch import accept_offer, reject_offer

router = APIRouter(prefix="/api/riders", tags=["riders"])


class EtaUpdate(BaseModel):
    order_id: UUID
    eta_minutes: int = Field(ge=0, le=240)


class LocationRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    is_online: bool = True
    eta_updates: list[EtaUpdate] = Field(default_factory=list, max_length=20)

    @field_validator("eta_updates")
    @classmethod
    def unique_eta_orders(cls, updates: list[EtaUpdate]) -> list[EtaUpdate]:
        order_ids = [update.order_id for update in updates]
        if len(order_ids) != len(set(order_ids)):
            raise ValueError("Only one ETA update is allowed per order")
        return updates


class RiderLocationResponse(BaseModel):
    rider_id: UUID
    latitude: float
    longitude: float
    is_online: bool
    sampled_at: datetime


class RiderOfferSummary(BaseModel):
    offer_id: UUID
    order_id: UUID


class RiderOffersResponse(BaseModel):
    offers: list[RiderOfferSummary]


class AssignmentResponse(BaseModel):
    id: UUID
    order_id: UUID
    rider_id: UUID
    status: str


async def get_owned_rider(session: AsyncSession, user: User) -> Rider:
    rider = await session.scalar(select(Rider).where(Rider.user_id == user.id))
    if rider is None:
        raise AppError(404, "not_found", "Rider profile not found")
    return rider


async def record_location(
    rider: Rider,
    payload: LocationRequest,
    user: User,
    session: AsyncSession,
) -> dict:
    order_ids = sorted({update.order_id for update in payload.eta_updates}, key=str)
    if order_ids:
        locked_orders = (
            await session.scalars(
                select(Order)
                .where(Order.id.in_(order_ids))
                .order_by(Order.id)
                .with_for_update()
            )
        ).all()
        if len(locked_orders) != len(order_ids):
            raise AppError(404, "not_found", "ETA order not found")

    rider = await session.scalar(
        select(Rider)
        .where(Rider.id == rider.id, Rider.user_id == user.id)
        .with_for_update()
    )
    if rider is None:
        raise AppError(403, "forbidden", "Rider profile mismatch")
    assignments: dict[UUID, DispatchAssignment] = {}
    if order_ids:
        rows = (
            await session.scalars(
                select(DispatchAssignment)
                .where(
                    DispatchAssignment.order_id.in_(order_ids),
                    DispatchAssignment.rider_id == rider.id,
                    DispatchAssignment.status.in_(["assigned", "picked_up"]),
                )
                .with_for_update()
            )
        ).all()
        assignments = {assignment.order_id: assignment for assignment in rows}
        if len(assignments) != len(order_ids):
            raise AppError(403, "forbidden", "ETA updates must belong to active rider assignments")
        for update in payload.eta_updates:
            assignments[update.order_id].eta_minutes = update.eta_minutes

    now = datetime.now(timezone.utc)
    rider.latitude = payload.latitude
    rider.longitude = payload.longitude
    rider.last_ping_at = now
    rider.is_online = payload.is_online
    rider_location = RiderLocation(
        rider_id=rider.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        sampled_at=now,
    )
    session.add(rider_location)
    await session.flush()
    await session.commit()

    redis = get_redis()
    try:
        if payload.is_online:
            await redis.geoadd("riders:geo", (payload.longitude, payload.latitude, str(rider.id)))
            await redis.set(f"riders:last_seen:{rider.id}", now.isoformat())
        else:
            await redis.zrem("riders:geo", str(rider.id))
            await redis.delete(f"riders:last_seen:{rider.id}")
        active_assignments = (
            await session.scalars(
                select(DispatchAssignment).where(
                    DispatchAssignment.rider_id == rider.id,
                    DispatchAssignment.status.in_(["assigned", "picked_up"]),
                )
            )
        ).all()
        for assignment in active_assignments:
            await redis.publish(
                f"order:{assignment.order_id}:events",
                json.dumps({
                    "id": str(rider_location.id),
                    "event_type": "rider.location",
                    "payload": {
                        "order_id": str(assignment.order_id),
                        "rider_id": str(rider.id),
                        "latitude": payload.latitude,
                        "longitude": payload.longitude,
                        "sampled_at": now.isoformat(),
                        "is_online": payload.is_online,
                        "eta_minutes": assignment.eta_minutes,
                    },
                }),
            )
    except RedisError as exc:
        raise AppError(503, "service_unavailable", "Rider location was saved but live updates are unavailable") from exc
    return {
        "rider_id": str(rider.id),
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "is_online": rider.is_online,
        "sampled_at": now.isoformat(),
    }


@router.post("/me/location", response_model=RiderLocationResponse)
async def update_location(
    payload: LocationRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    return await record_location(rider, payload, user, session)


@router.post("/location")
async def update_location_alias(
    payload: LocationRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await update_location(payload, user, session)


@router.get("/me/offers")
async def list_offers(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    offers = (
        await session.scalars(
            select(RiderOffer).where(
                RiderOffer.rider_id == rider.id,
                RiderOffer.status == "PENDING",
            ).order_by(RiderOffer.created_at)
        )
    ).all()
    return [
        {
            "id": str(offer.id),
            "order_id": str(offer.order_id),
            "status": offer.status,
            "expires_at": offer.expires_at.isoformat(),
        }
        for offer in offers
    ]


@router.post("/me/offers/{offer_id}/accept", response_model=AssignmentResponse)
async def accept_my_offer(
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


@router.post("/me/offers/{offer_id}/reject")
async def reject_my_offer(
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    offer = await reject_offer(session, offer_id, rider.id)
    return {"id": str(offer.id), "status": offer.status}


@router.post("/offers/{offer_id}/accept", response_model=AssignmentResponse)
async def accept_offer_alias(
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await accept_my_offer(offer_id, user, session)


@router.post("/offers/{offer_id}/reject")
async def reject_offer_alias(
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await reject_my_offer(offer_id, user, session)


@router.post("/{rider_id}/location", response_model=RiderLocationResponse)
async def update_location_by_id(
    rider_id: UUID,
    payload: LocationRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    if rider.id != rider_id:
        raise AppError(403, "forbidden", "Rider profile mismatch")
    return await record_location(rider, payload, user, session)


@router.get("/{rider_id}/offers", response_model=RiderOffersResponse)
async def list_rider_offers(
    rider_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    if rider.id != rider_id:
        raise AppError(403, "forbidden", "Rider profile mismatch")
    offers = (
        await session.scalars(
            select(RiderOffer)
            .where(
                RiderOffer.rider_id == rider.id,
                RiderOffer.status == "PENDING",
                RiderOffer.expires_at > datetime.now(timezone.utc),
            )
            .order_by(RiderOffer.created_at)
        )
    ).all()
    return {
        "offers": [
            {"offer_id": offer.id, "order_id": offer.order_id}
            for offer in offers
        ]
    }


@router.post(
    "/{rider_id}/offers/{offer_id}/accept",
    response_model=AssignmentResponse,
)
async def accept_rider_offer(
    rider_id: UUID,
    offer_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "rider":
        raise AppError(403, "forbidden", "Rider role required")
    rider = await get_owned_rider(session, user)
    if rider.id != rider_id:
        raise AppError(403, "forbidden", "Rider profile mismatch")
    assignment = await accept_offer(session, offer_id, rider.id)
    return {
        "id": str(assignment.id),
        "order_id": str(assignment.order_id),
        "rider_id": str(assignment.rider_id),
        "status": assignment.status,
    }
