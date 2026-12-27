"""Error responses share one shape: {"error": {"code", "message"}}."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

import structlog
from sqlalchemy.exc import OperationalError

logger = structlog.get_logger(__name__)


class AppError(Exception):
    def __init__(
        self,
        code: str | int,
        message: str,
        status_code: int | str = 400,
    ) -> None:
        # Route callers use AppError(status_code, code, message).
        # The canonical form is AppError(code, message, status_code).
        if isinstance(code, int):
            numeric_status = code
            error_code = message
            error_message = str(status_code)
            code = error_code
            message = error_message
            status_code = numeric_status
        else:
            status_code = status_code if isinstance(status_code, int) else 400
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message))


async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {404: "not_found", 405: "method_not_allowed", 401: "unauthorized", 403: "forbidden"}
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(codes.get(exc.status_code, "http_error"), message),
    )


async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    details = []
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", []) if part != "body"]
        details.append({"field": ".".join(location), "message": error.get("msg", "Invalid value")})
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": "Request validation failed", "details": details}},
    )


async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled_exception", error_type=type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content=error_body("internal_error", "Something went wrong"),
    )


async def database_unavailable_exception_handler(
    _request: Request, exc: OperationalError
) -> JSONResponse:
    """Report database connection/configuration failures without leaking driver details."""
    original = exc.orig
    sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    connection_failure = isinstance(original, (ConnectionError, OSError, TimeoutError))
    configuration_failure = isinstance(sqlstate, str) and (
        sqlstate.startswith(("08", "28", "3D")) or sqlstate == "57P03"
    )
    if not connection_failure and not configuration_failure:
        return await unhandled_exception_handler(_request, exc)

    logger.error(
        "database_unavailable",
        error_type=type(original).__name__,
        sqlstate=sqlstate,
    )
    return JSONResponse(
        status_code=503,
        content=error_body("service_unavailable", "A required service is unavailable"),
    )
