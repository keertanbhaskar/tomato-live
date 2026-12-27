"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    database_unavailable_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.health import build_health_payload, collect_health
from app.core.logging import configure_logging
from app.db.redis import close_redis
from app.db.session import engine
from app.api.auth import router as auth_router
from app.api.orders import router as orders_router
from app.api.payments import router as payments_router
from app.api.restaurants import router as restaurants_router
from app.api.tracking import router as tracking_router
from app.api.support import router as support_router
from app.api.addresses import router as addresses_router
from app.api.admin import router as admin_router
from app.api.dispatch import router as dispatch_router
from app.api.riders import router as riders_router
from app.api.eval import router as eval_router

settings = get_settings()
configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="Tomato Live",
    version=__version__,
    summary="Food delivery, rider dispatch, and live tracking API",
    lifespan=lifespan,
    docs_url=None if settings.environment in {"staging", "production"} else "/docs",
    redoc_url=None if settings.environment in {"staging", "production"} else "/redoc",
    openapi_url=None if settings.environment in {"staging", "production"} else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Idempotency-Key",
        "X-Signature",
        "X-Razorpay-Signature",
        "X-Razorpay-Event-Id",
        "X-Request-Id",
    ],
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_host_list or ["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(OperationalError, database_unavailable_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)
app.include_router(auth_router)
app.include_router(orders_router)
app.include_router(payments_router)
app.include_router(restaurants_router)
app.include_router(tracking_router)
app.include_router(support_router)
app.include_router(addresses_router)
app.include_router(admin_router)
app.include_router(dispatch_router)
app.include_router(riders_router)
app.include_router(eval_router)


async def health() -> JSONResponse:
    status_code, payload = build_health_payload(await collect_health())
    return JSONResponse(status_code=status_code, content=payload)


app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)
app.add_api_route("/ready", health, methods=["GET"], tags=["system"])
app.add_api_route("/api/health", health, methods=["GET"], tags=["system"])
