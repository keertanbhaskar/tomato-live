from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.models.auth import Customer, Restaurant, Rider, User
from app.models.orders import DispatchAssignment, Order, RiderLocation

router = APIRouter(prefix="/api/support", tags=["support"])


class SupportRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    order_id: UUID | None = None


class SupportLocation(BaseModel):
    latitude: float
    longitude: float
    sampled_at: datetime
    is_online: bool
    eta_minutes: int | None


class SupportResponse(BaseModel):
    answer: str
    grounded: bool
    order_id: UUID | None
    status: str | None = None
    payment_status: str | None = None
    delay_reason: str | None = None
    rider_location: SupportLocation | None = None


def _delay_reason(order: Order, has_assignment: bool, rider: Rider | None) -> str:
    if order.status == "CANCELLED":
        return "order_cancelled"
    if order.payment_status != "SUCCEEDED":
        return "payment_pending" if order.payment_status == "PENDING" else "payment_not_successful"
    if order.status == "PLACED":
        return "awaiting_restaurant_acceptance"
    if order.status == "ACCEPTED":
        return "restaurant_preparing"
    if order.status == "READY" and not has_assignment:
        return "awaiting_rider_assignment"
    if order.status == "READY" and has_assignment:
        return "rider_assigned"
    if order.status == "PICKED_UP":
        if rider is None or rider.last_ping_at is None:
            return "rider_location_unavailable"
        last_ping = rider.last_ping_at
        if last_ping.tzinfo is None:
            last_ping = last_ping.replace(tzinfo=timezone.utc)
        cutoff = datetime.now(timezone.utc).timestamp() - get_settings().rider_offline_after_seconds
        if last_ping.timestamp() < cutoff:
            return "rider_location_stale"
        return "rider_en_route"
    if order.status == "DELIVERED":
        return "delivered"
    return "status_unavailable"


@router.post("/ask", response_model=SupportResponse)
async def ask_support(
    payload: SupportRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> SupportResponse:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")

    order_query = select(Order).where(Order.customer_id == customer.id)
    if payload.order_id is not None:
        order_query = order_query.where(Order.id == payload.order_id)
    else:
        order_query = order_query.order_by(Order.created_at.desc()).limit(1)
    order = await session.scalar(order_query)
    if order is None:
        if payload.order_id is not None:
            raise AppError(404, "not_found", "Order not found")
        return SupportResponse(
            answer="I couldn't find an order for your account. Include an order ID to check a specific order.",
            grounded=False,
            order_id=None,
        )

    assignment = await session.scalar(
        select(DispatchAssignment)
        .where(DispatchAssignment.order_id == order.id)
        .order_by(DispatchAssignment.accepted_at.desc())
        .limit(1)
    )
    rider = await session.get(Rider, assignment.rider_id) if assignment is not None else None
    location = None
    if rider is not None:
        location = await session.scalar(
            select(RiderLocation)
            .where(RiderLocation.rider_id == rider.id)
            .order_by(RiderLocation.sampled_at.desc())
            .limit(1)
        )

    reason = _delay_reason(order, assignment is not None, rider)
    location_data = None
    if location is not None:
        location_data = SupportLocation(
            latitude=location.latitude,
            longitude=location.longitude,
            sampled_at=location.sampled_at,
            is_online=bool(rider and rider.is_online),
            eta_minutes=assignment.eta_minutes if assignment is not None else None,
        )

    question = payload.message.casefold()
    asks_where = any(term in question for term in ("where", "track", "location"))
    asks_delay = any(term in question for term in ("late", "delay", "why"))
    if asks_where:
        answer = f"Your order is currently {order.status.lower().replace('_', ' ')}."
        if location_data is not None:
            answer += (
                f" The rider's last recorded location was "
                f"{location_data.latitude:.6f}, {location_data.longitude:.6f} "
                f"at {location_data.sampled_at.isoformat()}."
            )
            if location_data.eta_minutes is not None:
                answer += f" The rider-reported ETA is {location_data.eta_minutes} minutes."
            else:
                answer += " A current rider-reported ETA is not available."
        elif order.status in {"READY", "PICKED_UP"}:
            answer += " A current rider location is not available."
        else:
            answer += " Rider tracking is not active yet."
    elif asks_delay:
        explanations = {
            "payment_pending": "Payment is still pending.",
            "payment_not_successful": "The payment record is not successful.",
            "awaiting_restaurant_acceptance": "The restaurant has not yet accepted the order.",
            "restaurant_preparing": "The order is accepted and its current recorded state is restaurant preparation.",
            "awaiting_rider_assignment": "The order is ready and no rider assignment is recorded.",
            "rider_assigned": "A rider assignment is recorded; pickup has not yet been recorded.",
            "rider_location_unavailable": "The order is picked up, but no rider location update is recorded.",
            "rider_location_stale": "The latest rider location is older than the configured online window; the cause is not recorded.",
            "rider_en_route": "The order is picked up and a recent rider location is recorded; no separate delay cause is stored.",
            "delivered": "The order is recorded as delivered.",
            "order_cancelled": "The order is recorded as cancelled.",
            "status_unavailable": "The system has no delay explanation for the current order state.",
        }
        answer = explanations[reason]
    else:
        answer = "I can answer questions about an order's recorded status, rider location, or recorded delivery delay."

    return SupportResponse(
        answer=answer,
        grounded=True,
        order_id=order.id,
        status=order.status,
        payment_status=order.payment_status,
        delay_reason=reason if asks_delay else None,
        rider_location=location_data if asks_where else None,
    )
