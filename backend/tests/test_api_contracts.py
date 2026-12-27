import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.api import eval as eval_api
from app.api import riders as riders_api
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import get_current_user
from app.db.session import get_session
from app.main import app
from app.models.auth import Customer, Rider, User
from app.models.orders import Address, DispatchAssignment, Order, RiderLocation, RiderOffer
from app.services.dispatch import accept_offer


class Result:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, scalar_results=(), scalar_rows=(), execute_result=None):
        self.scalar_results = list(scalar_results)
        self.scalar_rows = list(scalar_rows)
        self.execute_result = execute_result or SimpleNamespace(rowcount=1)
        self.added = []
        self.committed = False
        self.deleted = []

    async def scalar(self, *_args, **_kwargs):
        return self.scalar_results.pop(0)

    async def scalars(self, *_args, **_kwargs):
        rows = self.scalar_rows.pop(0)
        return Result(rows)

    async def execute(self, *_args, **_kwargs):
        return self.execute_result

    async def flush(self):
        for entity in self.added:
            if getattr(entity, "id", None) is None:
                entity.id = uuid.uuid4()

    async def commit(self):
        self.committed = True

    async def rollback(self):
        return None

    async def refresh(self, _entity):
        if getattr(_entity, "id", None) is None:
            _entity.id = uuid.uuid4()
        return None

    async def delete(self, entity):
        self.deleted.append(entity)

    def add(self, entity):
        self.added.append(entity)

    async def get(self, *_args, **_kwargs):
        return None


def test_required_contract_paths_are_registered_and_schemas_are_documented():
    schema = app.openapi()
    required = {
        "POST": "/api/auth/register",
        "POST": "/api/auth/login",
        "GET": "/api/auth/me",
        "GET": "/api/restaurants",
        "GET": "/api/restaurants/{restaurant_id}",
        "POST": "/api/restaurants",
        "PUT": "/api/restaurants/{restaurant_id}",
        "GET": "/api/restaurants/{restaurant_id}/menu",
        "GET": "/api/addresses",
        "POST": "/api/addresses",
        "PUT": "/api/addresses/{address_id}",
        "DELETE": "/api/addresses/{address_id}",
        "POST": "/api/orders",
        "GET": "/api/orders/{order_id}",
        "POST": "/api/orders/{order_id}/status",
        "POST": "/api/riders/{rider_id}/location",
        "GET": "/api/riders/{rider_id}/offers",
        "POST": "/api/riders/{rider_id}/offers/{offer_id}/accept",
        "GET": "/api/orders/{order_id}/track",
        "POST": "/api/payments/webhook",
        "POST": "/api/payments/checkout/{order_id}",
        "POST": "/api/payments/razorpay/verify/{order_id}",
        "POST": "/api/payments/razorpay/webhook",
        "POST": "/api/support/ask",
        "POST": "/api/eval/actors",
    }
    for method, path in required.items():
        assert method.lower() in schema["paths"][path], f"{method} {path}"

    order_response = schema["components"]["schemas"]["OrderResponse"]
    assert {"id", "status", "total", "total_paise"} <= set(order_response["properties"])
    offer_response = schema["components"]["schemas"]["RiderOffersResponse"]
    assert "offers" in offer_response["properties"]
    webhook = schema["paths"]["/api/payments/webhook"]["post"]
    assert webhook["parameters"][0]["name"] == "X-Signature"
    assert set(webhook["requestBody"]["content"]["application/json"]["schema"]["required"]) == {
        "event_id",
        "order_id",
        "status",
        "amount_paise",
    }
    assert "text/event-stream" in schema["paths"]["/api/orders/{order_id}/track"]["get"]["responses"]["200"]["content"]
    assert schema["paths"]["/api/support/ask"]["post"]["security"]
    assert not schema["paths"]["/api/payments/webhook"]["post"].get("security")
    assert not schema["paths"]["/api/payments/razorpay/webhook"]["post"].get("security")
    assert "Idempotency-Key" in {
        parameter["name"]
        for parameter in schema["paths"]["/api/orders"]["post"]["parameters"]
    }
    assert "/ready" in schema["paths"]


@pytest.mark.asyncio
async def test_address_update_and_delete_are_scoped_to_the_customer():
    user_id = uuid.uuid4()
    customer = Customer(id=uuid.uuid4(), user_id=user_id, name="Customer")
    address = Address(
        id=uuid.uuid4(),
        customer_id=customer.id,
        label="Home",
        line1="Old address",
        city="Bengaluru",
        latitude=12.9,
        longitude=77.6,
    )
    session = FakeSession([customer, address, None])
    user = User(id=user_id, email="customer@example.com", password_hash="hash", role="customer")

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.put(
                f"/api/addresses/{address.id}",
                json={
                    "label": "Work",
                    "line1": "New address",
                    "line2": None,
                    "city": "Bengaluru",
                    "latitude": 13.0,
                    "longitude": 77.7,
                },
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200
    assert response.json()["id"] == str(address.id)
    assert address.line1 == "New address"
    assert session.committed


@pytest.mark.asyncio
async def test_rider_offers_use_the_required_envelope():
    user_id = uuid.uuid4()
    rider = Rider(id=uuid.uuid4(), user_id=user_id, name="Rider", capacity=2)
    offer = RiderOffer(
        id=uuid.uuid4(),
        order_id=uuid.uuid4(),
        rider_id=rider.id,
        status="PENDING",
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=30),
    )
    session = FakeSession([rider], [[offer]])
    user = User(id=user_id, email="rider@example.com", password_hash="hash", role="rider")

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(f"/api/riders/{rider.id}/offers")
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200
    assert response.json() == {
        "offers": [{"offer_id": str(offer.id), "order_id": str(offer.order_id)}]
    }


@pytest.mark.asyncio
async def test_rider_location_contract_records_a_server_timestamp(monkeypatch):
    user_id = uuid.uuid4()
    rider = Rider(id=uuid.uuid4(), user_id=user_id, name="Rider", capacity=1)
    session = FakeSession([rider, rider], [[]])
    user = User(id=user_id, email="rider@example.com", password_hash="hash", role="rider")

    class FakeRedis:
        async def geoadd(self, *_args):
            return 1

        async def set(self, *_args, **_kwargs):
            return True

        async def zrem(self, *_args):
            return 1

        async def delete(self, *_args):
            return 1

        async def publish(self, *_args):
            return 1

    monkeypatch.setattr(riders_api, "get_redis", lambda: FakeRedis())

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                f"/api/riders/{rider.id}/location",
                json={"latitude": 12.97, "longitude": 77.59, "is_online": True},
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200
    assert response.json()["rider_id"] == str(rider.id)
    assert datetime.fromisoformat(response.json()["sampled_at"]).tzinfo is not None
    assert any(isinstance(item, RiderLocation) for item in session.added)


@pytest.mark.asyncio
async def test_late_offer_acceptance_is_rejected():
    now = datetime.now(timezone.utc)
    rider = Rider(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Rider",
        capacity=1,
        is_online=True,
        last_ping_at=now,
    )
    offer = RiderOffer(
        id=uuid.uuid4(),
        order_id=uuid.uuid4(),
        rider_id=rider.id,
        status="PENDING",
        expires_at=now - timedelta(seconds=1),
    )
    order = Order(
        id=offer.order_id,
        customer_id=uuid.uuid4(),
        restaurant_id=uuid.uuid4(),
        address_id=uuid.uuid4(),
        status="READY",
        payment_status="SUCCEEDED",
    )
    session = FakeSession(
        [offer, order, None, rider],
        execute_result=SimpleNamespace(rowcount=0),
    )
    with pytest.raises(AppError) as error:
        await accept_offer(session, offer.id, rider.id)
    assert error.value.status_code == 409
    assert error.value.code == "offer_expired"


@pytest.mark.asyncio
async def test_offer_acceptance_rejects_a_rider_at_capacity():
    now = datetime.now(timezone.utc)
    rider = Rider(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Rider",
        capacity=1,
        is_online=True,
        last_ping_at=now,
    )
    offer = RiderOffer(
        id=uuid.uuid4(),
        order_id=uuid.uuid4(),
        rider_id=rider.id,
        status="PENDING",
        expires_at=now + timedelta(seconds=30),
    )
    order = Order(
        id=offer.order_id,
        customer_id=uuid.uuid4(),
        restaurant_id=uuid.uuid4(),
        address_id=uuid.uuid4(),
        status="READY",
        payment_status="SUCCEEDED",
    )
    active_assignment = DispatchAssignment(
        id=uuid.uuid4(),
        order_id=uuid.uuid4(),
        rider_id=rider.id,
        status="assigned",
    )
    session = FakeSession(
        [offer, order, None, rider],
        [[active_assignment]],
        execute_result=SimpleNamespace(rowcount=1),
    )
    with pytest.raises(AppError) as error:
        await accept_offer(session, offer.id, rider.id)
    assert error.value.status_code == 409
    assert error.value.code == "rider_at_capacity"


@pytest.mark.asyncio
async def test_support_answers_from_only_the_authenticated_customers_order():
    user_id = uuid.uuid4()
    customer = Customer(id=uuid.uuid4(), user_id=user_id, name="Customer")
    order = Order(
        id=uuid.uuid4(),
        customer_id=customer.id,
        restaurant_id=uuid.uuid4(),
        address_id=uuid.uuid4(),
        status="PLACED",
        payment_status="SUCCEEDED",
    )
    session = FakeSession([customer, order, None])
    user = User(id=user_id, email="customer@example.com", password_hash="hash", role="customer")

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/support/ask",
                json={"message": "Why is my order late?", "order_id": str(order.id)},
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 200
    assert response.json()["grounded"] is True
    assert response.json()["status"] == "PLACED"
    assert response.json()["delay_reason"] == "awaiting_restaurant_acceptance"


@pytest.mark.asyncio
async def test_support_does_not_disclose_orders_owned_by_another_customer():
    user_id = uuid.uuid4()
    customer = Customer(id=uuid.uuid4(), user_id=user_id, name="Customer")
    session = FakeSession([customer, None])
    user = User(id=user_id, email="customer@example.com", password_hash="hash", role="customer")

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/support/ask",
                json={"message": "Where is my order?", "order_id": str(uuid.uuid4())},
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.asyncio
async def test_eval_actor_endpoint_is_disabled_when_flag_is_false(monkeypatch):
    monkeypatch.setattr(
        eval_api,
        "get_settings",
        lambda: SimpleNamespace(enable_eval_actors=False, environment="test"),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/eval/actors",
            json={"customers": [{"name": "Eval Customer", "email": "eval@example.com"}]},
        )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_eval_actor_tokens_and_rider_capacity_are_returned(monkeypatch):
    monkeypatch.setattr(
        eval_api,
        "get_settings",
        lambda: SimpleNamespace(enable_eval_actors=True, environment="evaluation"),
    )
    session = FakeSession([None], [[]])

    async def test_session():
        yield session

    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/eval/actors",
                json={
                    "customers": [{"name": "Eval Customer", "email": "eval@example.com"}],
                    "riders": [{"name": "Eval Rider", "email": "rider-eval@example.com", "capacity": 3}],
                },
            )
    finally:
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 201
    body = response.json()
    assert body["riders"][0]["capacity"] == 3
    assert body["customers"][0]["role"] == "customer"
    claims = jwt.decode(body["riders"][0]["access_token"], get_settings().jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == body["riders"][0]["user_id"]
