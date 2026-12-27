"""Redis-backed request limits for public authentication endpoints."""

import hashlib
import hmac

from fastapi import Request
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.redis import get_redis


async def enforce_rate_limit(
    request: Request,
    *,
    scope: str,
    limit: int,
    window_seconds: int,
    identity: str | None = None,
) -> None:
    settings = get_settings()
    client_host = request.client.host if request.client is not None else "unknown"
    identities = [client_host]
    if identity:
        identities.append(identity.strip().casefold())

    redis = get_redis()
    for value in identities:
        fingerprint = hmac.new(
            settings.jwt_secret.encode("utf-8"),
            value.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        key = f"rate-limit:{scope}:{fingerprint}"
        try:
            count = await redis.eval(
                """
                local count = redis.call('INCR', KEYS[1])
                if count == 1 then
                    redis.call('EXPIRE', KEYS[1], ARGV[1])
                end
                return count
                """,
                1,
                key,
                window_seconds,
            )
        except RedisError as exc:
            raise AppError(503, "service_unavailable", "Request protection is temporarily unavailable") from exc
        if count > limit:
            raise AppError(429, "rate_limited", "Too many requests; try again later")
