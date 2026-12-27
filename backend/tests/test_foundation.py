import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, ValidationError
from fastapi.exceptions import RequestValidationError
from starlette.requests import Request

from app.core.errors import AppError, error_body, unhandled_exception_handler, validation_exception_handler
from app.core.health import build_health_payload
from app.main import app
from app.workers.tasks import heartbeat


def test_health_payload_requires_every_dependency() -> None:
    status, body = build_health_payload(
        {"database": "ok", "postgis": "3.5", "redis": "ok"}
    )
    assert status == 200
    assert body["status"] == "ok"

    status, body = build_health_payload(
        {"database": "ok", "postgis": "unavailable", "redis": "ok"}
    )
    assert status == 503
    assert body["status"] == "degraded"


def test_error_body_has_the_shared_shape() -> None:
    assert error_body("not_found", "Order not found") == {
        "error": {"code": "not_found", "message": "Order not found"}
    }


def test_app_error_accepts_route_status_code_position() -> None:
    exc = AppError(401, "unauthorized", "Authentication required")
    assert exc.status_code == 401
    assert exc.code == "unauthorized"
    assert exc.message == "Authentication required"


@pytest.mark.asyncio
async def test_unknown_route_uses_the_error_shape() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.asyncio
async def test_health_reports_a_monkeypatched_dependency_check(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_health() -> dict[str, str]:
        return {"database": "ok", "postgis": "3.5 USE_GEOS=1", "redis": "ok"}

    monkeypatch.setattr("app.main.collect_health", fake_health)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["checks"]["redis"] == "ok"


@pytest.mark.asyncio
async def test_unhandled_errors_hide_the_exception_text() -> None:
    scope = {"type": "http", "method": "GET", "path": "/", "headers": []}
    response = await unhandled_exception_handler(Request(scope), RuntimeError("password=super-secret"))
    text = response.body.decode()
    assert response.status_code == 500
    assert "super-secret" not in text
    assert "internal_error" in text


@pytest.mark.asyncio
async def test_validation_errors_name_the_field() -> None:
    class Payment(BaseModel):
        amount: int

    with pytest.raises(ValidationError) as caught:
        Payment(amount="nope")
    response = await validation_exception_handler(
        Request({"type": "http", "method": "POST", "path": "/", "headers": []}),
        RequestValidationError(caught.value.errors()),
    )
    body = response.body.decode()
    assert response.status_code == 422
    assert "amount" in body
    assert "validation_error" in body


def test_heartbeat_task_does_not_need_a_broker() -> None:
    assert heartbeat.run() == {"status": "ok"}
