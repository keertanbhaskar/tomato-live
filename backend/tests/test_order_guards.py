import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import get_current_user
from app.db.session import get_session
from app.main import app
from app.models.auth import Customer, User
from app.models.orders import Order


class FakeSession:
    def __init__(self, customer, order=None):
        self.customer = customer
        self.order = order

    async def scalar(self, *_args):
        return self.customer

    async def get(self, *_args):
        return self.order


@pytest.mark.asyncio
async def test_order_creation_requires_a_verified_customer_phone():
    user = User(id=uuid.uuid4(), email="customer@example.com", password_hash="hash", role="customer")
    customer = Customer(id=uuid.uuid4(), user_id=user.id, name="Customer", phone="+919876543210")
    session = FakeSession(customer)

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/orders",
                headers={"Idempotency-Key": "phone-guard-test"},
                json={
                    "restaurant_id": str(uuid.uuid4()),
                    "address_id": str(uuid.uuid4()),
                    "items": [{"menu_item_id": str(uuid.uuid4()), "quantity": 1}],
                },
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "phone_verification_required"


@pytest.mark.asyncio
async def test_reviews_are_rejected_until_the_order_is_delivered():
    user = User(id=uuid.uuid4(), email="customer@example.com", password_hash="hash", role="customer")
    customer = Customer(id=uuid.uuid4(), user_id=user.id, name="Customer", phone="+919876543210")
    order = Order(
        id=uuid.uuid4(),
        customer_id=customer.id,
        restaurant_id=uuid.uuid4(),
        address_id=uuid.uuid4(),
        status="PLACED",
    )
    session = FakeSession(customer, order)

    async def current_user():
        return user

    async def test_session():
        yield session

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                f"/api/orders/{order.id}/review",
                json={"rating": 5, "comment": "Enjoyed the meal"},
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "order_not_delivered"
