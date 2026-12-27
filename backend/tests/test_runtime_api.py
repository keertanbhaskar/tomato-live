import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_session
from app.main import app


class InvalidDatabaseCredentials(Exception):
    sqlstate = "28P01"


class UnavailableSession:
    async def scalar(self, *_args, **_kwargs):
        raise OperationalError("SELECT ...", {}, InvalidDatabaseCredentials())

    async def scalars(self, *_args, **_kwargs):
        raise OperationalError("SELECT ...", {}, InvalidDatabaseCredentials())

    async def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT ...", {}, InvalidDatabaseCredentials())


@pytest.fixture
def database_unavailable():
    async def override_session():
        yield UnavailableSession()

    app.dependency_overrides[get_session] = override_session
    yield
    app.dependency_overrides.pop(get_session, None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/restaurants", None),
        (
            "POST",
            "/api/auth/login",
            {"email": "diagnostic@example.com", "password": "test-password"},
        ),
        (
            "POST",
            "/api/auth/register",
            {
                "email": "diagnostic@example.com",
                "password": "test-password",
                "role": "customer",
                "name": "Diagnostic",
            },
        ),
    ],
)
async def test_database_authentication_failure_returns_safe_503(
    database_unavailable, method, path, body
):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.request(method, path, json=body)

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "service_unavailable",
            "message": "A required service is unavailable",
        }
    }
    assert "28P01" not in response.text


@pytest.mark.asyncio
async def test_addresses_still_requires_authentication(database_unavailable):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/addresses")

    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": "Authentication required"}
    }


@pytest.mark.asyncio
async def test_restaurant_list_marks_sample_ratings_and_prefers_customer_reviews():
    from decimal import Decimal
    from types import SimpleNamespace
    from uuid import uuid4

    from app.api.restaurants import list_restaurants

    sample = SimpleNamespace(
        id=uuid4(),
        name="Demo Kitchen",
        latitude=12.97,
        longitude=77.59,
        image_url=None,
        demo_rating=Decimal("4.8"),
        cuisine="South Indian",
        delivery_estimate_minutes=25,
        is_active=True,
    )
    reviewed = SimpleNamespace(
        id=uuid4(),
        name="Reviewed Kitchen",
        latitude=12.97,
        longitude=77.59,
        image_url=None,
        demo_rating=Decimal("4.9"),
        cuisine="North Indian",
        delivery_estimate_minutes=35,
        is_active=True,
    )

    class Result:
        def all(self):
            return [(sample, None, None), (reviewed, 4.2, 7)]

    class Session:
        async def execute(self, _query):
            return Result()

    restaurants = await list_restaurants(Session())

    assert restaurants[0]["rating"] == 4.8
    assert restaurants[0]["review_count"] == 0
    assert restaurants[0]["rating_source"] == "sample"
    assert restaurants[0]["cuisine"] == "South Indian"
    assert restaurants[0]["delivery_estimate_minutes"] == 25
    assert restaurants[1]["rating"] == 4.2
    assert restaurants[1]["review_count"] == 7
    assert restaurants[1]["rating_source"] == "customer"


@pytest.mark.asyncio
async def test_public_menu_includes_category_and_availability():
    from types import SimpleNamespace
    from uuid import uuid4

    from app.api.restaurants import get_menu

    menu_item = SimpleNamespace(
        id=uuid4(),
        name="Masala Dosa",
        description="Crisp dosa with chutney.",
        image_url=None,
        category="South Indian",
        price_paise=14900,
        is_available=True,
    )

    class Result:
        def all(self):
            return [menu_item]

    class Session:
        async def scalars(self, _query):
            return Result()

    menu = await get_menu(uuid4(), Session())

    assert menu == [
        {
            "id": str(menu_item.id),
            "name": "Masala Dosa",
            "description": "Crisp dosa with chutney.",
            "image_url": None,
            "category": "South Indian",
            "price_paise": 14900,
            "is_available": True,
        }
    ]


def test_catalog_requests_normalize_metadata_and_reject_blank_category():
    from pydantic import ValidationError

    from app.api.restaurants import MenuItemRequest, RestaurantProfileRequest

    menu_item = MenuItemRequest(name=" Masala Dosa ", category=" Breakfast ", price_paise=14900)
    restaurant = RestaurantProfileRequest(cuisine=" South Indian ", delivery_estimate_minutes=25)

    assert menu_item.category == "Breakfast"
    assert menu_item.is_available is True
    assert restaurant.cuisine == "South Indian"
    assert restaurant.delivery_estimate_minutes == 25
    with pytest.raises(ValidationError):
        MenuItemRequest(name="Dish", category="   ", price_paise=100)


@pytest.mark.asyncio
async def test_health_returns_503_when_database_and_redis_are_unavailable(monkeypatch):
    async def unavailable_health():
        return {
            "database": "unavailable",
            "postgis": "unavailable",
            "redis": "unavailable",
        }

    monkeypatch.setattr("app.main.collect_health", unavailable_health)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "service": "tomato-live",
        "checks": {
            "database": "unavailable",
            "postgis": "unavailable",
            "redis": "unavailable",
        },
    }
