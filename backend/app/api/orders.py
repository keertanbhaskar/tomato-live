import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.models.auth import Customer, Restaurant, Rider, User
from app.models.orders import (
    Address,
    DispatchAssignment,
    Order,
    OrderItem,
    OrderEvent,
    OutboxEvent,
    RestaurantReview,
)
from app.schemas.orders import CreateOrderRequest, OrderResponse, OrderStatusUpdateRequest
from app.services.orders import LEGAL_TRANSITIONS, create_order

router = APIRouter(prefix="/api", tags=["orders"])


class RestaurantReviewRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


async def get_customer(session: AsyncSession, user: User) -> Customer:
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")
    return customer


async def get_owned_order(
    session: AsyncSession,
    order_id: uuid.UUID,
    user: User,
    *,
    for_update: bool = False,
) -> Order:
    if for_update:
        order = await session.scalar(
            select(Order).where(Order.id == order_id).with_for_update()
        )
    else:
        order = await session.get(Order, order_id)
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if user.role == "customer":
        customer = await get_customer(session, user)
        if order.customer_id != customer.id:
            raise AppError(403, "forbidden", "Order belongs to another customer")
    elif user.role == "restaurant":
        restaurant = await session.scalar(select(Restaurant).where(Restaurant.user_id == user.id))
        if restaurant is None or order.restaurant_id != restaurant.id:
            raise AppError(403, "forbidden", "Order belongs to another restaurant")
    elif user.role == "rider":
        rider = await session.scalar(select(Rider).where(Rider.user_id == user.id))
        assignment = None
        if rider is not None:
            assignment = await session.scalar(
                select(DispatchAssignment).where(
                    DispatchAssignment.order_id == order.id,
                    DispatchAssignment.rider_id == rider.id,
                )
            )
        if assignment is None:
            raise AppError(403, "forbidden", "Order is not assigned to this rider")
    elif user.role != "admin":
        raise AppError(403, "forbidden", "Insufficient role")
    return order


async def get_active_rider_assignment(
    session: AsyncSession,
    order: Order,
    user: User,
) -> DispatchAssignment:
    if user.role == "admin":
        candidate = await session.scalar(
            select(DispatchAssignment)
            .where(
                DispatchAssignment.order_id == order.id,
                DispatchAssignment.status.in_(["assigned", "picked_up"]),
            )
            .limit(1)
        )
        if candidate is None:
            raise AppError(409, "invalid_assignment_state", "Order has no active rider assignment")
        rider_query = select(Rider).where(Rider.id == candidate.rider_id).with_for_update()
    else:
        rider_query = select(Rider).where(Rider.user_id == user.id).with_for_update()
    rider = await session.scalar(rider_query)
    if rider is None:
        raise AppError(403, "forbidden", "Rider profile required")
    assignment = await session.scalar(
        select(DispatchAssignment)
        .where(
            DispatchAssignment.order_id == order.id,
            DispatchAssignment.rider_id == rider.id,
            DispatchAssignment.status.in_(["assigned", "picked_up"]),
        )
        .with_for_update()
    )
    if assignment is None:
        raise AppError(403, "forbidden", "Order is not actively assigned to this rider")
    return assignment


def serialize_order(order: Order, items: list[OrderItem], review: RestaurantReview | None) -> dict:
    return {
        "id": str(order.id),
        "customer_id": str(order.customer_id),
        "restaurant_id": str(order.restaurant_id),
        "address_id": str(order.address_id),
        "status": order.status,
        "payment_status": order.payment_status,
        "subtotal_paise": order.subtotal_paise,
        "tax_paise": order.tax_paise,
        "delivery_fee_paise": order.delivery_fee_paise,
        "total": order.total_paise,
        "total_paise": order.total_paise,
        "items": [
            {
                "id": str(item.id),
                "menu_item_id": str(item.menu_item_id),
                "name": item.name,
                "quantity": item.quantity,
                "unit_price_paise": item.unit_price_paise,
            }
            for item in items
        ],
        "review": (
            {"rating": review.rating, "comment": review.comment}
            if review is not None
            else None
        ),
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }


async def order_response(session: AsyncSession, order: Order) -> dict:
    items = (await session.scalars(select(OrderItem).where(OrderItem.order_id == order.id))).all()
    review = await session.scalar(select(RestaurantReview).where(RestaurantReview.order_id == order.id))
    return serialize_order(order, items, review)


@router.post("/orders", status_code=status.HTTP_201_CREATED, response_model=OrderResponse)
async def create(
    payload: CreateOrderRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Only customers can create orders")
    customer = await get_customer(session, user)
    if not customer.phone:
        raise AppError(409, "phone_required", "Add a phone number before placing an order")
    if customer.phone_verified_at is None:
        raise AppError(409, "phone_verification_required", "Verify your phone before placing an order")
    idempotency_key = idempotency_key.strip()
    if not idempotency_key:
        raise AppError(422, "validation_error", "Idempotency-Key cannot be blank")
    settings = get_settings()
    status, body, _order = await create_order(
        session,
        user.id,
        idempotency_key,
        payload.model_dump(mode="json"),
        settings.food_tax_basis_points,
        settings.delivery_fee_paise,
        settings.payment_provider,
    )
    return body


@router.get("/orders", response_model=list[OrderResponse])
async def list_customer_orders(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await get_customer(session, user)
    orders = (
        await session.scalars(
            select(Order)
            .where(Order.customer_id == customer.id)
            .order_by(Order.created_at.desc())
            .limit(20)
        )
    ).all()
    if not orders:
        return []
    order_ids = [order.id for order in orders]
    items = (
        await session.scalars(select(OrderItem).where(OrderItem.order_id.in_(order_ids)))
    ).all()
    reviews = (
        await session.scalars(select(RestaurantReview).where(RestaurantReview.order_id.in_(order_ids)))
    ).all()
    items_by_order: dict[uuid.UUID, list[OrderItem]] = {}
    reviews_by_order = {review.order_id: review for review in reviews}
    for item in items:
        items_by_order.setdefault(item.order_id, []).append(item)
    return [
        serialize_order(order, items_by_order.get(order.id, []), reviews_by_order.get(order.id))
        for order in orders
    ]


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    order = await get_owned_order(session, order_id, user)
    return await order_response(session, order)


@router.post("/orders/{order_id}/review", status_code=201)
async def review_delivered_order(
    order_id: uuid.UUID,
    payload: RestaurantReviewRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    order = await get_owned_order(session, order_id, user)
    if order.status != "DELIVERED":
        raise AppError(409, "order_not_delivered", "A review is available after delivery")
    existing = await session.scalar(
        select(RestaurantReview).where(RestaurantReview.order_id == order.id)
    )
    if existing is not None:
        raise AppError(409, "review_exists", "This order already has a review")
    review = RestaurantReview(
        order_id=order.id,
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        rating=payload.rating,
        comment=payload.comment,
    )
    session.add(review)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(409, "review_exists", "This order already has a review") from exc
    await session.refresh(review)
    return {
        "id": str(review.id),
        "order_id": str(review.order_id),
        "restaurant_id": str(review.restaurant_id),
        "rating": review.rating,
        "comment": review.comment,
        "created_at": review.created_at.isoformat(),
    }


async def transition_order(
    session: AsyncSession,
    order: Order,
    next_status: str,
    event_type: str,
    assignment: DispatchAssignment | None = None,
):
    if next_status not in LEGAL_TRANSITIONS.get(order.status, set()):
        raise AppError(409, "invalid_state_transition", f"Cannot transition {order.status} to {next_status}")
    order.status = next_status
    session.add(order)
    event = OrderEvent(order_id=order.id, event_type=event_type, payload={"status": next_status})
    session.add(event)
    await session.flush()
    session.add(OutboxEvent(
        event_type="order.status_changed",
        payload={
            "order_id": str(order.id),
            "event_id": str(event.id),
            "event_type": event_type,
            "status": next_status,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        },
    ))
    if next_status == "READY":
        session.add(OutboxEvent(
            event_type="order.ready",
            payload={"order_id": str(order.id), "event_id": str(event.id)},
        ))
    if assignment is not None:
        if next_status == "PICKED_UP":
            assignment.status = "picked_up"
        elif next_status == "DELIVERED":
            assignment.status = "completed"
            assignment.completed_at = datetime.now(timezone.utc)
        session.add(assignment)
    await session.commit()
    await session.refresh(order)
    return order


@router.post("/orders/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: uuid.UUID,
    payload: OrderStatusUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    next_status = payload.status
    order = await get_owned_order(session, order_id, user, for_update=True)
    assignment = None

    if next_status in {"ACCEPTED", "READY"}:
        if user.role != "restaurant":
            raise AppError(403, "forbidden", "Restaurant role required")
        if order.payment_status != "SUCCEEDED":
            raise AppError(409, "payment_required", "Order payment must succeed before restaurant processing")
    elif next_status in {"PICKED_UP", "DELIVERED"}:
        if user.role not in {"rider", "admin"}:
            raise AppError(403, "forbidden", "Rider role required")
        assignment = await get_active_rider_assignment(session, order, user)
        if next_status == "PICKED_UP" and assignment.status != "assigned":
            raise AppError(409, "invalid_assignment_state", "Order is not awaiting pickup")
        if next_status == "DELIVERED" and assignment.status != "picked_up":
            raise AppError(409, "invalid_assignment_state", "Order has not been picked up")
    elif next_status == "CANCELLED":
        if user.role not in {"customer", "restaurant"}:
            raise AppError(403, "forbidden", "Customer or restaurant role required")
        if not payload.reason:
            raise AppError(422, "validation_error", "Cancellation reason is required")
        order.cancellation_reason = payload.reason

    order = await transition_order(
        session,
        order,
        next_status,
        f"order.{next_status.lower()}",
        assignment,
    )
    return await order_response(session, order)


@router.post("/orders/{order_id}/accept", response_model=OrderResponse)
async def restaurant_accept(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "restaurant":
        raise AppError(403, "forbidden", "Restaurant role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    if order.payment_status != "SUCCEEDED":
        raise AppError(409, "payment_required", "Order payment must succeed before acceptance")
    order = await transition_order(session, order, "ACCEPTED", "order.accepted")
    return await order_response(session, order)


@router.post("/orders/{order_id}/reject", response_model=OrderResponse)
async def restaurant_reject(
    order_id: uuid.UUID,
    reason: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "restaurant":
        raise AppError(403, "forbidden", "Restaurant role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    if not reason:
        raise AppError(422, "validation_error", "Rejection reason is required")
    order.cancellation_reason = reason
    order = await transition_order(session, order, "CANCELLED", "order.rejected")
    return await order_response(session, order)


@router.post("/orders/{order_id}/ready", response_model=OrderResponse)
async def restaurant_ready(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "restaurant":
        raise AppError(403, "forbidden", "Restaurant role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    if order.payment_status != "SUCCEEDED":
        raise AppError(409, "payment_required", "Order payment must succeed")
    order = await transition_order(session, order, "READY", "order.ready")
    return await order_response(session, order)


@router.post("/orders/{order_id}/picked-up", response_model=OrderResponse)
async def rider_picked_up(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role not in {"rider", "admin"}:
        raise AppError(403, "forbidden", "Rider role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    assignment = await get_active_rider_assignment(session, order, user)
    if assignment.status != "assigned":
        raise AppError(409, "invalid_assignment_state", "Order is not awaiting pickup")
    order = await transition_order(session, order, "PICKED_UP", "order.picked_up", assignment)
    return await order_response(session, order)


@router.post("/orders/{order_id}/delivered", response_model=OrderResponse)
async def rider_delivered(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role not in {"rider", "admin"}:
        raise AppError(403, "forbidden", "Rider role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    assignment = await get_active_rider_assignment(session, order, user)
    if assignment.status != "picked_up":
        raise AppError(409, "invalid_assignment_state", "Order has not been picked up")
    order = await transition_order(session, order, "DELIVERED", "order.delivered", assignment)
    return await order_response(session, order)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: uuid.UUID,
    reason: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    order = await get_owned_order(session, order_id, user, for_update=True)
    if order.status not in {"PLACED", "ACCEPTED"}:
        raise AppError(409, "invalid_state_transition", "Order can no longer be cancelled")
    order.cancellation_reason = reason
    order = await transition_order(session, order, "CANCELLED", "order.cancelled")
    return await order_response(session, order)
