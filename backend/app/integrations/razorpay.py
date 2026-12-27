"""Razorpay Orders API and signature verification."""

import hashlib
import hmac
import re
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import AppError

RAZORPAY_API_URL = "https://api.razorpay.com/v1"
_PROVIDER_ID = re.compile(r"^[A-Za-z0-9_]{1,64}$")
_SIGNATURE = re.compile(r"^[A-Fa-f0-9]{64}$")


def ensure_configured(settings: Settings) -> None:
    if not all(
        (
            settings.razorpay_key_id,
            settings.razorpay_key_secret,
            settings.razorpay_webhook_secret,
        )
    ):
        raise AppError(503, "payment_unavailable", "Razorpay is not configured")


async def _request(
    method: str,
    path: str,
    settings: Settings,
    *,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_configured(settings)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            response = await client.request(
                method,
                f"{RAZORPAY_API_URL}{path}",
                auth=(settings.razorpay_key_id, settings.razorpay_key_secret),
                json=json_body,
            )
    except httpx.TimeoutException as exc:
        raise AppError(502, "payment_provider_unavailable", "Payment provider timed out") from exc
    except httpx.RequestError as exc:
        raise AppError(502, "payment_provider_unavailable", "Payment provider is unavailable") from exc

    if response.status_code >= 400:
        raise AppError(502, "payment_provider_rejected", "Payment provider could not process the request")
    try:
        payload = response.json()
    except ValueError as exc:
        raise AppError(502, "payment_provider_invalid_response", "Payment provider returned an invalid response") from exc
    if not isinstance(payload, dict):
        raise AppError(502, "payment_provider_invalid_response", "Payment provider returned an invalid response")
    return payload


async def create_order(
    amount_paise: int,
    receipt: str,
    settings: Settings,
) -> dict[str, Any]:
    payload = await _request(
        "POST",
        "/orders",
        settings,
        json_body={
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "notes": {"tomato_order_id": receipt},
        },
    )
    if (
        not isinstance(payload.get("id"), str)
        or payload.get("amount") != amount_paise
        or payload.get("currency") != "INR"
        or payload.get("status") != "created"
    ):
        raise AppError(502, "payment_provider_invalid_response", "Payment provider returned an invalid order")
    return payload


async def fetch_payment(payment_id: str, settings: Settings) -> dict[str, Any]:
    payload = await _request("GET", f"/payments/{payment_id}", settings)
    if not isinstance(payload.get("id"), str) or not isinstance(payload.get("status"), str):
        raise AppError(502, "payment_provider_invalid_response", "Payment provider returned an invalid payment")
    return payload


def verify_checkout_signature(
    order_id: str,
    payment_id: str,
    signature: str,
    key_secret: str,
) -> None:
    if not _PROVIDER_ID.fullmatch(order_id) or not _PROVIDER_ID.fullmatch(payment_id):
        raise AppError(400, "invalid_payment", "Payment identifiers are invalid")
    if not _SIGNATURE.fullmatch(signature):
        raise AppError(401, "invalid_payment_signature", "Payment signature is invalid")
    expected = hmac.new(
        key_secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise AppError(401, "invalid_payment_signature", "Payment signature is invalid")


def verify_webhook_signature(raw_body: bytes, signature: str, secret: str) -> None:
    if not _SIGNATURE.fullmatch(signature):
        raise AppError(401, "invalid_signature", "Payment webhook signature is invalid")
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise AppError(401, "invalid_signature", "Payment webhook signature is invalid")
