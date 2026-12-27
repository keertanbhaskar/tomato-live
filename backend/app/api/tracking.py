import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.redis import get_redis
from app.db.session import get_session
from app.models.auth import Customer, Rider, User
from app.models.orders import DispatchAssignment, Order, OrderEvent, RiderLocation

router = APIRouter(prefix="/api/orders", tags=["tracking"])


@router.get(
    "/{order_id}/track",
    responses={
        200: {
            "description": "Server-Sent Events containing order and rider updates.",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        }
    },
)
async def track_order(
    order_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    if user.role not in {"customer", "admin"}:
        raise AppError(403, "forbidden", "Customer role required")
    order = await session.get(Order, order_id)
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if user.role == "customer":
        customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
        if customer is None or order.customer_id != customer.id:
            raise AppError(403, "forbidden", "Order belongs to another customer")

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = f"order:{order_id}:events"
    try:
        await pubsub.subscribe(channel)
    except RedisError as exc:
        await pubsub.aclose()
        raise AppError(503, "service_unavailable", "Live tracking is temporarily unavailable") from exc

    events = (
        await session.scalars(
            select(OrderEvent)
            .where(OrderEvent.order_id == order_id)
            .order_by(OrderEvent.created_at, OrderEvent.id)
        )
    ).all()
    initial = [{
        "id": str(order.id),
        "event_type": "order.snapshot",
        "payload": {
            "status": order.status,
            "payment_status": order.payment_status,
            "updated_at": order.updated_at.isoformat(),
        },
    }]
    initial.extend([
        {
            "id": str(event.id),
            "event_type": event.event_type,
            "payload": event.payload,
            "created_at": event.created_at.isoformat(),
        }
        for event in events
    ])

    assignments = (
        await session.scalars(
            select(DispatchAssignment).where(
                DispatchAssignment.order_id == order_id,
                DispatchAssignment.status.in_(["assigned", "picked_up"]),
            )
        )
    ).all()
    for assignment in assignments:
        rider = await session.get(Rider, assignment.rider_id)
        location = await session.scalar(
            select(RiderLocation)
            .where(RiderLocation.rider_id == assignment.rider_id)
            .order_by(RiderLocation.sampled_at.desc())
            .limit(1)
        )
        if location is None and assignment.eta_minutes is None:
            continue
        initial.append({
            "id": str(location.id) if location is not None else str(assignment.id),
            "event_type": "rider.location",
            "payload": {
                "order_id": str(order_id),
                "rider_id": str(assignment.rider_id),
                "latitude": location.latitude if location is not None else None,
                "longitude": location.longitude if location is not None else None,
                "sampled_at": location.sampled_at.isoformat() if location is not None else None,
                "is_online": bool(rider and rider.is_online),
                "eta_minutes": assignment.eta_minutes,
            },
        })

    async def stream():
        yield "retry: 3000\n\n"
        try:
            for event in initial:
                yield f"id: {event['id']}\nevent: {event['event_type']}\ndata: {json.dumps(event)}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("data"):
                    event = message["data"]
                    if isinstance(event, bytes):
                        event = event.decode("utf-8")
                    payload = json.loads(event)
                    yield (
                        f"id: {payload['id']}\nevent: {payload['event_type']}"
                        f"\ndata: {event}\n\n"
                    )
                else:
                    yield ": heartbeat\n\n"
                await asyncio.sleep(0)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
