import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.exc import IntegrityError
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_rate_limit
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.db.redis import get_redis
from app.db.session import get_session
from app.integrations.msg91 import ensure_msg91_configured, send_otp, verify_otp
from app.models.auth import Customer, Restaurant, Rider, User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    PhoneOTPRequest,
    PhoneUpdateRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])


def normalize_phone(phone: str) -> str:
    value = phone.strip()
    if not re.fullmatch(r"\+?[0-9\s().-]+", value):
        raise AppError(422, "validation_error", "Enter a valid phone number with country code")
    digits = "".join(character for character in value if character.isdigit())
    if not value.startswith("+") and len(digits) == 10:
        if digits.startswith("0"):
            raise AppError(422, "validation_error", "Enter a valid phone number with country code")
        digits = f"91{digits}"
    elif not value.startswith("+") and not (len(digits) == 12 and digits.startswith("91")):
        raise AppError(422, "validation_error", "Use a 10-digit Indian number or an international number with +")
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        raise AppError(422, "validation_error", "Enter a valid phone number with country code")
    return f"+{digits}"


@router.post("/register", status_code=201, response_model=AuthResponse)
async def register(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    settings = get_settings()
    if settings.environment in {"staging", "production"}:
        if len(payload.password) < 12:
            raise AppError(422, "validation_error", "Passwords must be at least 12 characters")
        if payload.role != "customer":
            raise AppError(403, "forbidden", "Public registration is limited to customers")
        await enforce_rate_limit(
            request,
            scope="auth-register",
            limit=settings.auth_register_limit_per_hour,
            window_seconds=3600,
            identity=str(payload.email),
        )
    existing = await session.scalar(select(User).where(User.email == str(payload.email).lower()))
    if existing is not None:
        raise AppError(409, "conflict", "Email is already registered")

    user = User(
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    session.add(user)
    await session.flush()

    if payload.role == "customer":
        phone = normalize_phone(payload.phone) if payload.phone else None
        session.add(Customer(user_id=user.id, name=payload.name, phone=phone))
    elif payload.role == "restaurant":
        if payload.latitude is None or payload.longitude is None:
            raise AppError(422, "validation_error", "Restaurant latitude and longitude are required")
        session.add(Restaurant(
            user_id=user.id,
            name=payload.name,
            latitude=payload.latitude,
            longitude=payload.longitude,
        ))
    elif payload.role == "rider":
        session.add(Rider(
            user_id=user.id,
            name=payload.name,
            capacity=payload.capacity,
            is_online=False,
        ))

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(409, "conflict", "Account could not be created; verify the email is unique") from exc
    await session.refresh(user)
    return AuthResponse(
        access_token=create_access_token(user),
        role=user.role,
        user_id=user.id,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    settings = get_settings()
    if settings.environment in {"staging", "production"}:
        await enforce_rate_limit(
            request,
            scope="auth-login",
            limit=settings.auth_login_limit_per_minute,
            window_seconds=60,
            identity=str(payload.email),
        )
    user = await session.scalar(
        select(User).where(User.email == str(payload.email).lower(), User.is_active.is_(True))
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(401, "unauthorized", "Invalid email or password")
    return AuthResponse(
        access_token=create_access_token(user),
        role=user.role,
        user_id=user.id,
    )


@router.get("/me", response_model=MeResponse, response_model_exclude_unset=True)
async def me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    profile = {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }
    if user.role == "customer":
        customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
        profile.update(
            {
                "name": customer.name if customer else None,
                "phone": customer.phone if customer else None,
                "phone_verified": bool(customer and customer.phone_verified_at),
            }
        )
    return profile


@router.patch("/me/phone")
async def update_phone(
    payload: PhoneUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None:
        raise AppError(403, "forbidden", "Customer profile required")
    customer.phone = normalize_phone(payload.phone)
    customer.phone_verified_at = None
    await session.commit()
    return {"phone": customer.phone, "phone_verified": False}


@router.post("/me/phone/otp")
async def request_phone_otp(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None or not customer.phone:
        raise AppError(409, "phone_required", "Add a phone number before verifying it")
    if customer.phone_verified_at is not None:
        raise AppError(409, "phone_already_verified", "This phone number is already verified")

    settings = get_settings()
    ensure_msg91_configured(settings)
    if settings.environment in {"staging", "production"}:
        await enforce_rate_limit(
            request,
            scope="phone-otp",
            limit=settings.phone_otp_limit_per_hour,
            window_seconds=3600,
            identity=customer.phone,
        )
    redis = get_redis()
    cooldown_key = f"phone-otp:send:{user.id}"
    try:
        reserved = await redis.set(
            cooldown_key,
            "1",
            ex=settings.phone_otp_send_cooldown_seconds,
            nx=True,
        )
    except RedisError as exc:
        raise AppError(503, "service_unavailable", "Phone verification is temporarily unavailable") from exc
    if not reserved:
        raise AppError(429, "rate_limited", "Wait before requesting another verification code")

    await send_otp(customer.phone, settings)
    return {"message": "Verification code sent"}


@router.post("/me/phone/otp/verify")
async def confirm_phone_otp(
    payload: PhoneOTPRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role != "customer":
        raise AppError(403, "forbidden", "Customer role required")
    customer = await session.scalar(select(Customer).where(Customer.user_id == user.id))
    if customer is None or not customer.phone:
        raise AppError(409, "phone_required", "Add a phone number before verifying it")
    if customer.phone_verified_at is not None:
        return {"phone_verified": True}

    settings = get_settings()
    ensure_msg91_configured(settings)
    redis = get_redis()
    attempt_key = f"phone-otp:attempts:{user.id}"
    try:
        attempts = await redis.incr(attempt_key)
        if attempts == 1:
            await redis.expire(attempt_key, 600)
    except RedisError as exc:
        raise AppError(503, "service_unavailable", "Phone verification is temporarily unavailable") from exc
    if attempts > settings.phone_otp_max_attempts:
        raise AppError(429, "rate_limited", "Too many verification attempts; request a new code later")

    await verify_otp(customer.phone, payload.otp, settings)
    customer.phone_verified_at = datetime.now(timezone.utc)
    await session.commit()
    return {"phone_verified": True}
