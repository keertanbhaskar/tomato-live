import hashlib
import hmac

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations import razorpay


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        razorpay_key_id="rzp_test_public",
        razorpay_key_secret="secret-key",
        razorpay_webhook_secret="webhook-secret",
    )


@pytest.mark.asyncio
async def test_create_order_uses_paise_and_validates_provider_response(monkeypatch):
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/v1/orders"
        assert request.headers["authorization"].startswith("Basic ")
        assert request.read() == (
            b'{"amount":12925,"currency":"INR","receipt":"order-uuid",'
            b'"notes":{"tomato_order_id":"order-uuid"}}'
        )
        return httpx.Response(
            200,
            json={
                "id": "order_provider_1",
                "amount": 12925,
                "currency": "INR",
                "status": "created",
            },
        )

    original_client = httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        razorpay.httpx,
        "AsyncClient",
        lambda timeout: original_client(transport=transport, timeout=timeout),
    )

    result = await razorpay.create_order(12925, "order-uuid", _settings())
    assert result["id"] == "order_provider_1"


def test_checkout_signature_is_bound_to_provider_order_and_payment():
    message = b"order_provider_1|pay_provider_1"
    signature = hmac.new(b"secret-key", message, hashlib.sha256).hexdigest()

    razorpay.verify_checkout_signature(
        "order_provider_1",
        "pay_provider_1",
        signature,
        "secret-key",
    )
    with pytest.raises(AppError):
        razorpay.verify_checkout_signature(
            "order_provider_1",
            "different_payment",
            signature,
            "secret-key",
        )


def test_webhook_signature_uses_the_exact_raw_body():
    raw_body = b'{"event":"payment.captured"}'
    signature = hmac.new(b"webhook-secret", raw_body, hashlib.sha256).hexdigest()

    razorpay.verify_webhook_signature(raw_body, signature, "webhook-secret")
    with pytest.raises(AppError):
        razorpay.verify_webhook_signature(raw_body + b" ", signature, "webhook-secret")
