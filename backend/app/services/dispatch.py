import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.orders import DispatchAssignment, Order, RiderOffer
from app.models.auth import Rider


async def accept_offer(
    session: AsyncSession,
    offer_id: uuid.UUID,
    rider_id: uuid.UUID,
) -> DispatchAssignment:
    now = datetime.now(timezone.utc)
    offer = await session.scalar(
        select(RiderOffer).where(RiderOffer.id == offer_id, RiderOffer.rider_id == rider_id)
    )
    if offer is None:
        raise AppError(404, "not_found", "Offer not found")

    order = await session.scalar(
        select(Order).where(Order.id == offer.order_id).with_for_update()
    )
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if order.status != "READY":
        raise AppError(409, "invalid_state_transition", "Order is no longer ready for dispatch")

    existing_assignment = await session.scalar(
        select(DispatchAssignment).where(
            DispatchAssignment.order_id == order.id,
            DispatchAssignment.status.in_(["assigned", "picked_up"]),
        )
    )
    if existing_assignment is not None:
        raise AppError(409, "order_already_assigned", "Order already has an active assignment")

    rider = await session.scalar(
        select(Rider).where(Rider.id == rider_id).with_for_update()
    )
    if rider is None:
        raise AppError(404, "not_found", "Rider not found")
    if not rider.is_online:
        raise AppError(409, "rider_offline", "Rider is offline")
    settings = get_settings()
    last_ping = rider.last_ping_at
    if (
        last_ping is None
        or now - (last_ping.replace(tzinfo=timezone.utc) if last_ping.tzinfo is None else last_ping)
        > timedelta(seconds=settings.rider_offline_after_seconds)
    ):
        raise AppError(409, "rider_offline", "Rider location is stale")

    result = await session.execute(
        update(RiderOffer)
        .where(
            RiderOffer.id == offer.id,
            RiderOffer.status == "PENDING",
            RiderOffer.expires_at > now,
        )
        .values(status="ACCEPTED")
    )
    if result.rowcount != 1:
        raise AppError(409, "offer_expired", "Offer is no longer pending")

    active_assignments = (
        await session.scalars(
            select(DispatchAssignment).where(
                DispatchAssignment.rider_id == rider.id,
                DispatchAssignment.status.in_(["assigned", "picked_up"]),
            )
        )
    ).all()
    if len(active_assignments) >= rider.capacity:
        await session.rollback()
        raise AppError(409, "rider_at_capacity", "Rider capacity is full")

    assignment = DispatchAssignment(order_id=order.id, rider_id=rider.id, status="assigned")
    session.add(assignment)
    await session.flush()
    await session.commit()
    await session.refresh(assignment)
    return assignment


async def reject_offer(session: AsyncSession, offer_id: uuid.UUID, rider_id: uuid.UUID) -> RiderOffer:
    offer = await session.scalar(
        select(RiderOffer).where(RiderOffer.id == offer_id, RiderOffer.rider_id == rider_id)
    )
    if offer is None:
        raise AppError(404, "not_found", "Offer not found")
    if offer.status != "PENDING":
        raise AppError(409, "invalid_offer_state", "Offer is no longer pending")
    offer.status = "REJECTED"
    await session.commit()
    await session.refresh(offer)
    return offer
