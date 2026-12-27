"""Insert repeatable, development-only restaurant and menu examples."""

import asyncio
import secrets
import uuid

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.auth import Restaurant, User
from app.models.orders import MenuItem
from app.scripts.demo_catalog import DEMO_RESTAURANTS


def _demo_id(kind: str, slug: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"https://tomato-live.local/demo/{kind}/{slug}")


async def seed_demo_data() -> None:
    if get_settings().environment != "development":
        raise RuntimeError("Demo restaurant data can only be seeded in development.")

    async with SessionLocal() as session:
        for restaurant_data in DEMO_RESTAURANTS:
            slug = restaurant_data["slug"]
            owner_id = _demo_id("owner", slug)
            owner_email = f"{slug}@example.invalid"
            owner = await session.get(User, owner_id)

            if owner is None:
                email_owner = await session.scalar(select(User).where(User.email == owner_email))
                if email_owner is not None:
                    raise RuntimeError(f"Reserved demo email is already in use: {owner_email}")
                owner = User(
                    id=owner_id,
                    email=owner_email,
                    password_hash=hash_password(secrets.token_urlsafe(32)),
                    role="restaurant",
                    is_active=False,
                )
                session.add(owner)
                await session.flush()
            elif owner.email != owner_email or owner.role != "restaurant":
                raise RuntimeError(f"Reserved demo owner ID is already in use: {owner_id}")
            owner.is_active = False

            restaurant_id = _demo_id("restaurant", slug)
            restaurant = await session.get(Restaurant, restaurant_id)
            if restaurant is None:
                restaurant = Restaurant(
                    id=restaurant_id,
                    user_id=owner_id,
                    name=restaurant_data["name"],
                    demo_rating=restaurant_data["demo_rating"],
                    cuisine=restaurant_data["cuisine"],
                    delivery_estimate_minutes=restaurant_data["delivery_estimate_minutes"],
                    latitude=restaurant_data["latitude"],
                    longitude=restaurant_data["longitude"],
                    image_url=restaurant_data["image_url"],
                    is_active=True,
                )
                session.add(restaurant)
            elif restaurant.user_id != owner_id:
                raise RuntimeError(f"Reserved demo restaurant ID is already in use: {restaurant_id}")
            else:
                restaurant.name = restaurant_data["name"]
                restaurant.demo_rating = restaurant_data["demo_rating"]
                restaurant.cuisine = restaurant_data["cuisine"]
                restaurant.delivery_estimate_minutes = restaurant_data["delivery_estimate_minutes"]
                restaurant.latitude = restaurant_data["latitude"]
                restaurant.longitude = restaurant_data["longitude"]
                restaurant.image_url = restaurant_data["image_url"]
                restaurant.is_active = True

            for menu_data in restaurant_data["menu"]:
                menu_id = _demo_id("menu-item", f"{slug}/{menu_data['slug']}")
                item = await session.get(MenuItem, menu_id)
                item_values = {key: value for key, value in menu_data.items() if key != "slug"}
                if item is None:
                    session.add(MenuItem(id=menu_id, restaurant_id=restaurant_id, **item_values))
                elif item.restaurant_id != restaurant_id:
                    raise RuntimeError(f"Reserved demo menu ID is already in use: {menu_id}")
                else:
                    for key, value in item_values.items():
                        setattr(item, key, value)
                    item.is_available = True

        await session.commit()

    restaurant_count = len(DEMO_RESTAURANTS)
    menu_item_count = sum(len(restaurant["menu"]) for restaurant in DEMO_RESTAURANTS)
    print(
        f"Ready: {restaurant_count} demo restaurants and {menu_item_count} menu items "
        "with sample ratings. No customer reviews were added."
    )


async def main() -> None:
    try:
        await seed_demo_data()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
