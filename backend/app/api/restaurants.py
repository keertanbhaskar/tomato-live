from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from app.core.errors import AppError
from app.core.security import get_current_user, require_role
from app.db.session import get_session
from app.models.auth import Restaurant, User
from app.models.orders import MenuItem, RestaurantReview

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


class MenuItemRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None
    image_url: AnyHttpUrl | None = None
    category: str = Field(default="Other", min_length=1, max_length=80)
    price_paise: int = Field(ge=0)
    is_available: bool = True

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class MenuItemResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    image_url: str | None
    category: str
    price_paise: int
    is_available: bool


class RestaurantProfileRequest(BaseModel):
    image_url: AnyHttpUrl | None = None
    cuisine: str | None = Field(default=None, max_length=80)
    delivery_estimate_minutes: int | None = Field(default=None, ge=1, le=240)

    @field_validator("cuisine", mode="before")
    @classmethod
    def normalize_cuisine(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value


class RestaurantCreateRequest(BaseModel):
    owner_user_id: UUID
    name: str = Field(min_length=1, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    image_url: AnyHttpUrl | None = None
    cuisine: str | None = Field(default=None, max_length=80)
    delivery_estimate_minutes: int | None = Field(default=None, ge=1, le=240)

    @field_validator("name", "cuisine", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value


class RestaurantUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    image_url: AnyHttpUrl | None = None
    cuisine: str | None = Field(default=None, max_length=80)
    delivery_estimate_minutes: int | None = Field(default=None, ge=1, le=240)
    is_active: bool | None = None

    @field_validator("name", "cuisine", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value


class RestaurantResponse(BaseModel):
    id: UUID
    name: str
    latitude: float
    longitude: float
    image_url: str | None
    cuisine: str | None
    delivery_estimate_minutes: int | None
    rating: float | None
    review_count: int
    rating_source: str | None
    is_active: bool


class RestaurantProfileResponse(BaseModel):
    id: UUID
    name: str
    image_url: str | None
    cuisine: str | None
    delivery_estimate_minutes: int | None
    latitude: float
    longitude: float


class RestaurantProfileUpdateResponse(BaseModel):
    image_url: str | None
    cuisine: str | None
    delivery_estimate_minutes: int | None


async def get_owned_restaurant(user: User, session: AsyncSession) -> Restaurant:
    restaurant = await session.scalar(select(Restaurant).where(Restaurant.user_id == user.id))
    if restaurant is None:
        raise AppError(404, "not_found", "Restaurant profile not found")
    return restaurant


def restaurant_response(
    restaurant: Restaurant,
    rating: float | None = None,
    review_count: int = 0,
) -> dict:
    sample_rating = rating is None and restaurant.demo_rating is not None
    displayed_rating = restaurant.demo_rating if sample_rating else rating
    return {
        "id": str(restaurant.id),
        "name": restaurant.name,
        "latitude": restaurant.latitude,
        "longitude": restaurant.longitude,
        "image_url": restaurant.image_url,
        "cuisine": restaurant.cuisine,
        "delivery_estimate_minutes": restaurant.delivery_estimate_minutes,
        "rating": round(float(displayed_rating), 1) if displayed_rating is not None else None,
        "review_count": int(review_count or 0),
        "rating_source": "sample" if sample_rating else "customer" if rating is not None else None,
        "is_active": restaurant.is_active,
    }


async def restaurant_details(session: AsyncSession, restaurant: Restaurant) -> dict:
    rating, review_count = (
        await session.execute(
            select(func.avg(RestaurantReview.rating), func.count(RestaurantReview.id)).where(
                RestaurantReview.restaurant_id == restaurant.id
            )
        )
    ).one()
    return restaurant_response(restaurant, rating, review_count)


@router.get("", response_model=list[RestaurantResponse])
async def list_restaurants(session: AsyncSession = Depends(get_session)) -> list[dict]:
    rating_summary = (
        select(
            RestaurantReview.restaurant_id.label("restaurant_id"),
            func.avg(RestaurantReview.rating).label("rating"),
            func.count(RestaurantReview.id).label("review_count"),
        )
        .group_by(RestaurantReview.restaurant_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(Restaurant, rating_summary.c.rating, rating_summary.c.review_count)
            .outerjoin(rating_summary, rating_summary.c.restaurant_id == Restaurant.id)
            .where(Restaurant.is_active.is_(True))
            .order_by(Restaurant.name)
        )
    ).all()
    response = []
    for restaurant, rating, review_count in rows:
        response.append(restaurant_response(restaurant, rating, review_count))
    return response


@router.post("", status_code=status.HTTP_201_CREATED, response_model=RestaurantResponse)
async def create_restaurant(
    payload: RestaurantCreateRequest,
    user: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    owner = await session.scalar(
        select(User).where(User.id == payload.owner_user_id, User.role == "restaurant")
    )
    if owner is None:
        raise AppError(404, "not_found", "Restaurant owner account not found")
    existing = await session.scalar(select(Restaurant.id).where(Restaurant.user_id == owner.id))
    if existing is not None:
        raise AppError(409, "conflict", "Restaurant owner already has a restaurant")

    restaurant = Restaurant(
        user_id=owner.id,
        name=payload.name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        image_url=str(payload.image_url) if payload.image_url else None,
        cuisine=payload.cuisine,
        delivery_estimate_minutes=payload.delivery_estimate_minutes,
        is_active=True,
    )
    session.add(restaurant)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppError(409, "conflict", "Restaurant owner already has a restaurant") from exc
    await session.refresh(restaurant)
    return restaurant_response(restaurant)


@router.get("/me", response_model=RestaurantProfileResponse)
async def get_my_restaurant(
    user: User = Depends(require_role("restaurant")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    restaurant = await get_owned_restaurant(user, session)
    return {
        "id": str(restaurant.id),
        "name": restaurant.name,
        "image_url": restaurant.image_url,
        "cuisine": restaurant.cuisine,
        "delivery_estimate_minutes": restaurant.delivery_estimate_minutes,
        "latitude": restaurant.latitude,
        "longitude": restaurant.longitude,
    }


@router.patch("/me", response_model=RestaurantProfileUpdateResponse)
async def update_my_restaurant(
    payload: RestaurantProfileRequest,
    user: User = Depends(require_role("restaurant")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    restaurant = await get_owned_restaurant(user, session)
    if "image_url" in payload.model_fields_set:
        restaurant.image_url = str(payload.image_url) if payload.image_url else None
    if "cuisine" in payload.model_fields_set:
        restaurant.cuisine = payload.cuisine
    if "delivery_estimate_minutes" in payload.model_fields_set:
        restaurant.delivery_estimate_minutes = payload.delivery_estimate_minutes
    await session.commit()
    return {
        "image_url": restaurant.image_url,
        "cuisine": restaurant.cuisine,
        "delivery_estimate_minutes": restaurant.delivery_estimate_minutes,
    }


@router.get("/me/menu", response_model=list[MenuItemResponse])
async def get_my_menu(
    user: User = Depends(require_role("restaurant")),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    restaurant = await get_owned_restaurant(user, session)
    items = (
        await session.scalars(select(MenuItem).where(MenuItem.restaurant_id == restaurant.id))
    ).all()
    return [
        {
            "id": str(item.id),
            "name": item.name,
            "description": item.description,
            "image_url": item.image_url,
            "category": item.category,
            "price_paise": item.price_paise,
            "is_available": item.is_available,
        }
        for item in items
    ]


@router.get("/{restaurant_id}/menu", response_model=list[MenuItemResponse])
async def get_menu(restaurant_id: UUID, session: AsyncSession = Depends(get_session)) -> list[dict]:
    items = (
        await session.scalars(
            select(MenuItem)
            .join(Restaurant, MenuItem.restaurant_id == Restaurant.id)
            .where(
                Restaurant.is_active.is_(True),
                Restaurant.id == restaurant_id,
                MenuItem.is_available.is_(True),
            )
        )
    ).all()
    return [
        {
            "id": str(item.id),
            "name": item.name,
            "description": item.description,
            "image_url": item.image_url,
            "category": item.category,
            "price_paise": item.price_paise,
            "is_available": item.is_available,
        }
        for item in items
    ]


@router.post("/me/menu", response_model=MenuItemResponse)
async def add_menu_item(
    payload: MenuItemRequest,
    user: User = Depends(require_role("restaurant")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    restaurant = await get_owned_restaurant(user, session)
    item = MenuItem(
        restaurant_id=restaurant.id,
        name=payload.name,
        description=payload.description,
        image_url=str(payload.image_url) if payload.image_url else None,
        category=payload.category.strip(),
        price_paise=payload.price_paise,
        is_available=payload.is_available,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return {
        "id": str(item.id),
        "name": item.name,
        "description": item.description,
        "image_url": item.image_url,
        "category": item.category,
        "price_paise": item.price_paise,
        "is_available": item.is_available,
    }


@router.get("/{restaurant_id}", response_model=RestaurantResponse)
async def get_restaurant(
    restaurant_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> dict:
    restaurant = await session.scalar(
        select(Restaurant).where(Restaurant.id == restaurant_id, Restaurant.is_active.is_(True))
    )
    if restaurant is None:
        raise AppError(404, "not_found", "Restaurant not found")
    return await restaurant_details(session, restaurant)


@router.put("/{restaurant_id}", response_model=RestaurantResponse)
async def update_restaurant(
    restaurant_id: UUID,
    payload: RestaurantUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user.role not in {"restaurant", "admin"}:
        raise AppError(403, "forbidden", "Restaurant owner or admin role required")
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise AppError(404, "not_found", "Restaurant not found")
    if user.role == "restaurant" and restaurant.user_id != user.id:
        raise AppError(403, "forbidden", "Restaurant belongs to another owner")
    if user.role != "admin" and "is_active" in payload.model_fields_set:
        raise AppError(403, "forbidden", "Only admins can change restaurant availability")

    restaurant.name = payload.name
    restaurant.latitude = payload.latitude
    restaurant.longitude = payload.longitude
    restaurant.image_url = str(payload.image_url) if payload.image_url else None
    restaurant.cuisine = payload.cuisine
    restaurant.delivery_estimate_minutes = payload.delivery_estimate_minutes
    if user.role == "admin" and payload.is_active is not None:
        restaurant.is_active = payload.is_active
    await session.commit()
    await session.refresh(restaurant)
    return await restaurant_details(session, restaurant)
