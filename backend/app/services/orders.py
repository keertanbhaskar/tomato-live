from hashlib import sha256
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.money import apply_basis_points
from app.models.auth import Customer, Restaurant
from app.models.orders import Address, IdempotencyKey, MenuItem, Order, OrderItem, OutboxEvent, Payment

LEGAL_TRANSITIONS = {
    "PLACED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"READY", "CANCELLED"},
    "READY": {"PICKED_UP"},
    "PICKED_UP": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}


async def get_customer_for_user(session: AsyncSession, user_id: UUID) -> Customer:
    customer = await session.scalar(select(Customer).where(Customer.user_id == user_id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")
    return customer


def request_hash(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return sha256(raw).hexdigest()


async def create_order(
    session: AsyncSession,
    user_id: UUID,
    idempotency_key: str,
    payload: dict,
    tax_basis_points: int,
    delivery_fee_paise: int,
    payment_provider: str = "mock",
) -> tuple[int, dict, Order]:
    body_hash = request_hash(payload)
    existing = await session.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.key == idempotency_key,
            IdempotencyKey.user_id == user_id,
        )
    )
    if existing is not None:
        if existing.request_hash != body_hash:
            raise AppError(409, "conflict", "Idempotency key reused with a different request")
        response_body = dict(existing.response_body)
        response_body.setdefault("total", response_body.get("total_paise"))
        existing_order = await session.get(Order, UUID(str(response_body["id"])))
        if existing_order is None:
            raise AppError(409, "conflict", "Idempotent order response is no longer available")
        return existing.response_status, response_body, existing_order

    customer = await get_customer_for_user(session, user_id)
    address = await session.scalar(
        select(Address).where(Address.id == payload["address_id"], Address.customer_id == customer.id)
    )
    if address is None:
        raise AppError(404, "not_found", "Address not found")

    restaurant = await session.scalar(
        select(Restaurant).where(
            Restaurant.id == payload["restaurant_id"],
            Restaurant.is_active.is_(True),
        )
    )
    if restaurant is None:
        raise AppError(404, "not_found", "Restaurant not found")

    subtotal = 0
    item_rows: list[dict] = []
    for item in payload["items"]:
        menu_item = await session.scalar(
            select(MenuItem).where(
                MenuItem.id == item["menu_item_id"],
                MenuItem.restaurant_id == payload["restaurant_id"],
                MenuItem.is_available.is_(True),
            )
        )
        if menu_item is None:
            raise AppError(404, "not_found", "Menu item not found")
        quantity = item["quantity"]
        subtotal += menu_item.price_paise * quantity
        item_rows.append({
            "menu_item": menu_item,
            "quantity": quantity,
        })

    tax_paise = apply_basis_points(subtotal, tax_basis_points)
    total_paise = subtotal + tax_paise + delivery_fee_paise
    order = Order(
        customer_id=customer.id,
        restaurant_id=payload["restaurant_id"],
        address_id=address.id,
        status="PLACED",
        payment_status="PENDING",
        subtotal_paise=subtotal,
        tax_paise=tax_paise,
        delivery_fee_paise=delivery_fee_paise,
        total_paise=total_paise,
    )
    session.add(order)
    await session.flush()

    created_items = []
    for row in item_rows:
        menu_item = row["menu_item"]
        order_item = OrderItem(
            order_id=order.id,
            menu_item_id=menu_item.id,
            name=menu_item.name,
            quantity=row["quantity"],
            unit_price_paise=menu_item.price_paise,
        )
        session.add(order_item)
        await session.flush()
        created_items.append(order_item)

    payment = Payment(order_id=order.id, provider=payment_provider, status="PENDING", amount_paise=total_paise)
    session.add(payment)
    await session.flush()

    items = [
        {
            "id": str(order_item.id),
            "menu_item_id": str(row["menu_item"].id),
            "name": row["menu_item"].name,
            "quantity": row["quantity"],
            "unit_price_paise": row["menu_item"].price_paise,
        }
        for row, order_item in zip(item_rows, created_items)
    ]
    response = {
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
        "items": items,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }
    session.add(IdempotencyKey(
        key=idempotency_key,
        user_id=user_id,
        request_hash=body_hash,
        response_status=201,
        response_body=response,
    ))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        concurrent_request = await session.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.key == idempotency_key,
                IdempotencyKey.user_id == user_id,
            )
        )
        if concurrent_request is None:
            raise
        if concurrent_request.request_hash != body_hash:
            raise AppError(409, "conflict", "Idempotency key reused with a different request") from exc
        existing_order = await session.get(
            Order,
            UUID(str(concurrent_request.response_body["id"])),
        )
        if existing_order is None:
            raise AppError(409, "conflict", "Idempotent order response is no longer available") from exc
        return concurrent_request.response_status, concurrent_request.response_body, existing_order
    await session.refresh(order)
    return 201, response, order
