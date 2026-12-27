"""MSG91 OTP API client."""

import httpx

from app.core.config import Settings
from app.core.errors import AppError

MSG91_OTP_URL = "https://control.msg91.com/api/v5/otp"


def ensure_msg91_configured(settings: Settings) -> None:
    if not settings.msg91_auth_key or not settings.msg91_template_id:
        raise AppError(503, "phone_verification_unavailable", "Phone verification is not configured")


def _parse_response(response: httpx.Response, *, verification: bool) -> dict:
    if response.status_code >= 500:
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider is unavailable")
    try:
        body = response.json()
    except ValueError as exc:
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider returned an invalid response") from exc
    if response.status_code >= 400 or not isinstance(body, dict):
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider rejected the request")
    if str(body.get("type", "")).lower() != "success":
        if verification:
            raise AppError(422, "invalid_otp", "The verification code is invalid or expired")
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider rejected the request")
    return body


async def _request(method: str, url: str, **kwargs) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            return await client.request(method, url, **kwargs)
    except httpx.TimeoutException as exc:
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider timed out") from exc
    except httpx.RequestError as exc:
        raise AppError(502, "phone_verification_unavailable", "Phone verification provider is unavailable") from exc


async def send_otp(phone: str, settings: Settings) -> None:
    ensure_msg91_configured(settings)
    response = await _request(
        "POST",
        MSG91_OTP_URL,
        headers={"authkey": settings.msg91_auth_key},
        json={
            "template_id": settings.msg91_template_id,
            "mobile": phone.lstrip("+"),
            "otp_length": 6,
            "otp_expiry": 5,
        },
    )
    _parse_response(response, verification=False)


async def verify_otp(phone: str, otp: str, settings: Settings) -> None:
    ensure_msg91_configured(settings)
    response = await _request(
        "GET",
        f"{MSG91_OTP_URL}/verify",
        headers={"authkey": settings.msg91_auth_key},
        params={"mobile": phone.lstrip("+"), "otp": otp},
    )
    _parse_response(response, verification=True)
