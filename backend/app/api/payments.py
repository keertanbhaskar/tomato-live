import hashlib
import hmac
import json
import time
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.integrations import razorpay
from app.models.auth import Customer, User
from app.models.orders import Order, Payment, PaymentEvent
from app.schemas.orders import MockPaymentRequest

router = APIRouter(prefix="/api/payments", tags=["payments"])


class PaymentWebhookRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=255)
    order_id: uuid.UUID
    status: Literal["SUCCEEDED", "FAILED"]
    amount_paise: StrictInt = Field(gt=0)
    provider_reference: str | None = Field(default=None, max_length=255)

    @field_validator("event_id")
    @classmethod
    def normalize_event_id(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("event_id cannot be blank")
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: str) -> str:
        return value.upper() if isinstance(value, str) else value


class PaymentWebhookResponse(BaseModel):
    order_id: uuid.UUID
    payment_status: Literal["SUCCEEDED", "FAILED"]


class CheckoutResponse(BaseModel):
    provider: Literal["mock", "razorpay"]
    key_id: str | None = None
    razorpay_order_id: str | None = None
    amount_paise: int | None = None
    currency: str | None = None


class RazorpayVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    razorpay_order_id: str = Field(min_length=1, max_length=64)
    razorpay_payment_id: str = Field(min_length=1, max_length=64)
    razorpay_signature: str = Field(min_length=1, max_length=128)


class RazorpayWebhookResponse(BaseModel):
    received: bool


def verify_signature(raw_body: bytes, signature: str, secret: str, tolerance: int) -> None:
    values = {}
    for part in signature.split(","):
        if "=" in part:
            key, value = part.split("=", 1)
            values[key.strip()] = value.strip()
    timestamp_text = values.get("t")
    supplied = values.get("v1")
    if timestamp_text is None or supplied is None:
        raise AppError(401, "invalid_signature", "Payment webhook signature is missing")
    try:
        if not timestamp_text.isascii() or not timestamp_text.isdigit():
            raise ValueError
        timestamp = int(timestamp_text)
    except ValueError:
        raise AppError(401, "invalid_signature", "Payment webhook timestamp is invalid")
    if abs(int(time.time()) - timestamp) > tolerance:
        raise AppError(401, "invalid_signature", "Payment webhook timestamp is outside tolerance")
    expected = hmac.new(
        secret.encode("utf-8"),
        timestamp_text.encode("ascii") + b"." + raw_body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, supplied):
        raise AppError(401, "invalid_signature", "Payment webhook signature is invalid")


async def get_owned_order_and_payment(
    session: AsyncSession,
    order_id: uuid.UUID,
    user: User,
) -> tuple[Order, Payment]:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.customer_id == customer.id)
        .with_for_update()
    )
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    payment = await session.scalar(
        select(Payment).where(Payment.order_id == order.id).with_for_update()
    )
    if payment is None:
        raise AppError(404, "not_found", "Payment not found")
    return order, payment


async def record_provider_event(
    session: AsyncSession,
    *,
    order: Order,
    payment: Payment,
    event_id: str,
    payload_hash: str,
    payment_status: Literal["SUCCEEDED", "FAILED"],
    payment_reference: str | None,
) -> None:
    existing = await session.scalar(
        select(PaymentEvent).where(PaymentEvent.event_id == event_id)
    )
    if existing is not None:
        if existing.payload_hash != payload_hash:
            raise AppError(409, "duplicate_event", "Payment event ID was reused with a different payload")
        return

    session.add(PaymentEvent(
        event_id=event_id,
        payment_id=payment.id,
        payload_hash=payload_hash,
    ))
    if not (payment.status == "SUCCEEDED" and payment_status == "FAILED"):
        payment.status = payment_status
        order.payment_status = payment_status
    if payment_reference:
        payment.provider_reference = payment_reference
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        duplicate = await session.scalar(
            select(PaymentEvent).where(PaymentEvent.event_id == event_id)
        )
        if duplicate is None or duplicate.payload_hash != payload_hash:
            raise AppError(409, "duplicate_event", "Payment event ID was already processed")


@router.post(
    "/checkout/{order_id}",
    response_model=CheckoutResponse,
    status_code=status.HTTP_200_OK,
)
async def create_checkout(
    order_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    if settings.payment_provider == "mock":
        if settings.environment in {"staging", "production"}:
            raise AppError(503, "payment_unavailable", "Live payment processing is not configured")
        if user.role != "customer":
            raise AppError(403, "forbidden", "Customer role required")
        order = await session.get(Order, order_id)
        customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
        if order is None or customer is None or order.customer_id != customer.id:
            raise AppError(404, "not_found", "Order not found")
        return {"provider": "mock"}

    order, payment = await get_owned_order_and_payment(session, order_id, user)
    if order.status == "CANCELLED" or payment.status == "SUCCEEDED":
        raise AppError(409, "invalid_payment_state", "This order cannot accept payment")
    if payment.provider != "razorpay":
        raise AppError(409, "invalid_payment_state", "Payment provider does not match this deployment")

    if payment.razorpay_order_id is None:
        provider_order = await razorpay.create_order(
            payment.amount_paise,
            str(order.id),
            settings,
        )
        payment.razorpay_order_id = provider_order["id"]
        await session.commit()
    return {
        "provider": "razorpay",
        "key_id": settings.razorpay_key_id,
        "razorpay_order_id": payment.razorpay_order_id,
        "amount_paise": payment.amount_paise,
        "currency": "INR",
    }


@router.post(
    "/razorpay/verify/{order_id}",
    response_model=PaymentWebhookResponse,
)
async def verify_razorpay_payment(
    order_id: uuid.UUID,
    payload: RazorpayVerifyRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    if settings.payment_provider != "razorpay":
        raise AppError(404, "not_found", "Razorpay payments are not enabled")
    order, payment = await get_owned_order_and_payment(session, order_id, user)
    if payment.razorpay_order_id != payload.razorpay_order_id:
        raise AppError(400, "invalid_payment", "Payment does not match this order")
    razorpay.verify_checkout_signature(
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
        settings.razorpay_key_secret,
    )
    provider_payment = await razorpay.fetch_payment(payload.razorpay_payment_id, settings)
    if (
        provider_payment.get("order_id") != payment.razorpay_order_id
        or provider_payment.get("amount") != payment.amount_paise
        or provider_payment.get("currency") != "INR"
        or provider_payment.get("status") != "captured"
    ):
        raise AppError(409, "payment_not_captured", "Payment is not captured for the expected amount")

    event_payload = json.dumps(
        {
            "order_id": payload.razorpay_order_id,
            "payment_id": payload.razorpay_payment_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    await record_provider_event(
        session,
        order=order,
        payment=payment,
        event_id=f"razorpay.checkout:{payload.razorpay_payment_id}",
        payload_hash=hashlib.sha256(event_payload).hexdigest(),
        payment_status="SUCCEEDED",
        payment_reference=payload.razorpay_payment_id,
    )
    return {"order_id": str(order.id), "payment_status": "SUCCEEDED"}


@router.post("/razorpay/webhook", response_model=RazorpayWebhookResponse)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(..., alias="X-Razorpay-Signature"),
    x_razorpay_event_id: str = Header(..., alias="X-Razorpay-Event-Id", min_length=1, max_length=255),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    if settings.payment_provider != "razorpay":
        raise AppError(404, "not_found", "Razorpay payments are not enabled")
    raw_body = await request.body()
    razorpay.verify_webhook_signature(raw_body, x_razorpay_signature, settings.razorpay_webhook_secret)
    try:
        payload = json.loads(raw_body)
        event_type = payload["event"]
        entity = payload["payload"]["payment"]["entity"]
        provider_order_id = entity["order_id"]
        payment_id = entity["id"]
        amount_paise = entity["amount"]
        currency = entity["currency"]
        provider_status = entity["status"]
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise AppError(400, "invalid_webhook", "Webhook body does not match the Razorpay event schema") from exc

    if event_type not in {"payment.captured", "payment.failed"}:
        return {"received": True}
    if (
        not isinstance(provider_order_id, str)
        or not isinstance(payment_id, str)
        or type(amount_paise) is not int
        or currency != "INR"
        or provider_status != ("captured" if event_type == "payment.captured" else "failed")
    ):
        raise AppError(400, "invalid_webhook", "Razorpay payment fields are invalid")

    payment_lookup = await session.scalar(
        select(Payment).where(Payment.razorpay_order_id == provider_order_id)
    )
    if payment_lookup is None:
        raise AppError(404, "not_found", "Payment order not found")
    order = await session.scalar(
        select(Order).where(Order.id == payment_lookup.order_id).with_for_update()
    )
    payment = await session.scalar(
        select(Payment).where(Payment.order_id == payment_lookup.order_id).with_for_update()
    )
    if order is None or payment is None:
        raise AppError(404, "not_found", "Payment order not found")
    if amount_paise != payment.amount_paise or payment.provider != "razorpay":
        raise AppError(400, "invalid_webhook", "Payment amount does not match order total")

    status_value: Literal["SUCCEEDED", "FAILED"] = (
        "SUCCEEDED" if event_type == "payment.captured" else "FAILED"
    )
    await record_provider_event(
        session,
        order=order,
        payment=payment,
        event_id=f"razorpay.webhook:{x_razorpay_event_id}",
        payload_hash=hashlib.sha256(raw_body).hexdigest(),
        payment_status=status_value,
        payment_reference=payment_id,
    )
    return {"received": True}


@router.post(
    "/webhook",
    response_model=PaymentWebhookResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": PaymentWebhookRequest.model_json_schema(),
                }
            },
        }
    },
)
async def payment_webhook(
    request: Request,
    x_signature: str = Header(..., alias="X-Signature"),
    session: AsyncSession = Depends(get_session),
) -> dict:
    raw_body = await request.body()
    settings = get_settings()
    if settings.payment_provider != "mock":
        raise AppError(404, "not_found", "This webhook contract is disabled for the active payment provider")
    verify_signature(raw_body, x_signature, settings.payment_webhook_secret, settings.payment_webhook_tolerance_seconds)
    try:
        payload = PaymentWebhookRequest.model_validate_json(raw_body)
    except (ValidationError, ValueError, UnicodeDecodeError) as exc:
        raise AppError(400, "invalid_webhook", "Webhook body does not match the payment event schema") from exc

    payment = await session.scalar(select(Payment).where(Payment.order_id == payload.order_id))
    if payment is None:
        raise AppError(404, "not_found", "Payment not found")
    order = await session.get(Order, payload.order_id)
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if payload.amount_paise != order.total_paise or payload.amount_paise != payment.amount_paise:
        raise AppError(400, "invalid_webhook", "Payment amount does not match order total")

    replay = await session.scalar(
        select(PaymentEvent).where(PaymentEvent.event_id == payload.event_id)
    )
    if replay is not None:
        raise AppError(409, "duplicate_event", "Payment event already processed")

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    try:
        session.add(PaymentEvent(
            event_id=payload.event_id,
            payment_id=payment.id,
            payload_hash=payload_hash,
        ))
        payment.status = payload.status
        payment.provider_reference = payload.provider_reference
        order.payment_status = payload.status
        await session.flush()
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise AppError(409, "duplicate_event", "Payment event already processed")
    await session.refresh(payment)
    return {"order_id": str(payload.order_id), "payment_status": payload.status}


@router.post("/mock/{order_id}", response_model=PaymentWebhookResponse)
async def mock_payment(
    order_id: uuid.UUID,
    payload: MockPaymentRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    settings = get_settings()
    if settings.environment in {"staging", "production"} or settings.payment_provider != "mock":
        raise AppError(404, "not_found", "Mock payments are disabled")
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    order = await session.get(Order, order_id)
    if order is None:
        raise AppError(404, "not_found", "Order not found")
    if customer is None or order.customer_id != customer.id:
        raise AppError(403, "forbidden", "Order belongs to another customer")
    payment = await session.scalar(select(Payment).where(Payment.order_id == order_id))
    if payment is None:
        raise AppError(404, "not_found", "Payment not found")
    if payment.provider != "mock":
        raise AppError(409, "invalid_payment_state", "Mock payments are not available for this order")
    status = "SUCCEEDED" if payload.outcome == "success" else "FAILED"
    payment.status = status
    order.payment_status = status
    await session.commit()
    return {"order_id": str(order_id), "payment_status": status}
