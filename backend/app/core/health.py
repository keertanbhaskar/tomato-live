"""Dependency checks used by the process health endpoints."""

import structlog
from sqlalchemy import text

from app.db.redis import get_redis
from app.db.session import engine

logger = structlog.get_logger(__name__)


async def collect_health() -> dict[str, str]:
    checks = {
        "database": "unavailable",
        "postgis": "unavailable",
        "redis": "unavailable",
    }
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            checks["database"] = "ok"
            try:
                version = await connection.scalar(text("SELECT PostGIS_Version()"))
                checks["postgis"] = str(version) if version else "unavailable"
            except Exception as exc:
                logger.error("postgis_check_failed", error_type=type(exc).__name__)
    except Exception as exc:
        logger.error("database_check_failed", error_type=type(exc).__name__)

    try:
        if await get_redis().ping():
            checks["redis"] = "ok"
    except Exception as exc:
        logger.error("redis_check_failed", error_type=type(exc).__name__)
    return checks


def build_health_payload(checks: dict[str, str]) -> tuple[int, dict[str, object]]:
    healthy = (
        checks.get("database") == "ok"
        and checks.get("redis") == "ok"
        and checks.get("postgis") not in {None, "", "unavailable"}
    )
    return (
        200 if healthy else 503,
        {
            "status": "ok" if healthy else "degraded",
            "service": "tomato-live",
            "checks": checks,
        },
    )
