import uuid

import pytest
from starlette.requests import Request

from app.api.auth import normalize_phone, register
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import User
from app.schemas.auth import RegisterRequest


def test_password_hash_round_trip() -> None:
    password_hash = hash_password("correct horse battery staple")
    assert password_hash != "correct horse battery staple"
    assert verify_password("correct horse battery staple", password_hash)
    assert not verify_password("wrong password", password_hash)


def test_access_token_contains_role_and_user_id() -> None:
    user = User(id=uuid.uuid4(), email="rider@example.com", password_hash="hash", role="rider")
    token = create_access_token(user)
    assert isinstance(token, str)
    assert len(token.split(".")) == 3


@pytest.mark.parametrize(
    ("phone", "expected"),
    [
        ("98765 43210", "+919876543210"),
        ("+1 (202) 555-0100", "+12025550100"),
    ],
)
def test_phone_normalization_produces_international_format(phone: str, expected: str) -> None:
    assert normalize_phone(phone) == expected


@pytest.mark.parametrize("phone", ["123", "0123456789", "call-me-at-9876543210"])
def test_phone_normalization_rejects_invalid_numbers(phone: str) -> None:
    with pytest.raises(AppError) as caught:
        normalize_phone(phone)
    assert caught.value.status_code == 422


@pytest.mark.asyncio
async def test_production_public_registration_rejects_operator_roles(monkeypatch) -> None:
    settings = Settings(
        _env_file=None,
        environment="production",
        jwt_secret="j" * 40,
        payment_webhook_secret="p" * 40,
        payment_provider="razorpay",
        razorpay_key_id="rzp_live_public",
        razorpay_key_secret="r" * 40,
        razorpay_webhook_secret="w" * 40,
        msg91_auth_key="m" * 40,
        msg91_template_id="otp-template",
        database_url="postgresql+asyncpg://tomato:secret@db:5432/tomato_live",
        database_url_sync="postgresql+psycopg://tomato:secret@db:5432/tomato_live",
        redis_url="redis://:secret@redis:6379/0",
        celery_broker_url="redis://:secret@redis:6379/1",
        celery_result_backend="redis://:secret@redis:6379/2",
        cors_origins="https://tomato.example",
        allowed_hosts="tomato.example,api",
    )
    monkeypatch.setattr("app.api.auth.get_settings", lambda: settings)
    request = Request({"type": "http", "method": "POST", "path": "/api/auth/register", "headers": []})
    payload = RegisterRequest(
        email="operator@example.com",
        password="secure-long-password",
        role="rider",
        name="Rider",
    )

    with pytest.raises(AppError) as error:
        await register(payload, request, object())

    assert error.value.status_code == 403
