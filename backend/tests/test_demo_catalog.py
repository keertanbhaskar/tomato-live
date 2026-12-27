from app.scripts.demo_catalog import DEMO_RESTAURANTS


def test_demo_catalog_has_twelve_restaurants_and_six_orderable_menu_items_each():
    assert len(DEMO_RESTAURANTS) == 12
    assert len({restaurant["slug"] for restaurant in DEMO_RESTAURANTS}) == 12
    assert {
        "demo-pizza-kitchen",
        "demo-biryani-house",
        "demo-burger-bar",
    }.issubset({restaurant["slug"] for restaurant in DEMO_RESTAURANTS})

    for restaurant in DEMO_RESTAURANTS:
        assert restaurant["cuisine"]
        assert restaurant["delivery_estimate_minutes"] > 0
        assert 1 <= restaurant["demo_rating"] <= 5
        assert len(restaurant["menu"]) == 6
        for item in restaurant["menu"]:
            assert item["name"]
            assert item["description"]
            assert item["category"]
            assert item["price_paise"] > 0
            assert item["is_available"] is True
            assert item["image_url"].startswith("https://images.unsplash.com/")

    assert sum(len(restaurant["menu"]) for restaurant in DEMO_RESTAURANTS) == 72
    assert {
        "South Indian",
        "North Indian",
        "Chinese",
        "Cafe",
        "Desserts",
        "Bakery",
    }.issubset({restaurant["cuisine"] for restaurant in DEMO_RESTAURANTS})
