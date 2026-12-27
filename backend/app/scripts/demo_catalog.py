"""Deterministic demo restaurant and menu fixtures for local development."""

from decimal import Decimal

_PHOTO = "https://images.unsplash.com/{photo}?auto=format&fit=crop&w=1200&q=85"


def _item(slug: str, name: str, category: str, price_paise: int, photo: str, description: str) -> dict:
    return {
        "slug": slug,
        "name": name,
        "description": description,
        "image_url": _PHOTO.format(photo=photo),
        "category": category,
        "price_paise": price_paise,
        "is_available": True,
    }


def _restaurant(
    slug: str,
    name: str,
    cuisine: str,
    delivery_estimate_minutes: int,
    demo_rating: str,
    latitude: float,
    longitude: float,
    photo: str,
    menu: tuple[dict, ...],
) -> dict:
    return {
        "slug": slug,
        "name": name,
        "cuisine": cuisine,
        "delivery_estimate_minutes": delivery_estimate_minutes,
        "demo_rating": Decimal(demo_rating),
        "latitude": latitude,
        "longitude": longitude,
        "image_url": _PHOTO.format(photo=photo),
        "menu": menu,
    }


DEMO_RESTAURANTS = (
    _restaurant(
        "demo-biryani-house", "Demo Biryani House", "Biryani", 35, "4.7", 12.9750, 77.6060,
        "photo-1589301760014-d929f3979dbc",
        (
            _item("veg-dum-biryani", "Veg Dum Biryani", "Biryani", 22900, "photo-1589301760014-d929f3979dbc", "Basmati rice layered with vegetables and aromatic spices."),
            _item("chicken-biryani", "Chicken Biryani", "Biryani", 28900, "photo-1589301760014-d929f3979dbc", "Fragrant dum-cooked rice served with tender chicken."),
            _item("paneer-biryani", "Paneer Biryani", "Biryani", 24900, "photo-1546833999-b9f581a1996d", "Spiced basmati rice with paneer and fresh herbs."),
            _item("chicken-kebab", "Chicken Seekh Kebab", "Starters", 19900, "photo-1603894584373-5ac82b2ae398", "Grilled chicken kebabs with a side of mint yogurt."),
            _item("cucumber-raita", "Cucumber Raita", "Sides", 5900, "photo-1540189549336-e6e99c3679fe", "Cool yogurt with cucumber, cumin, and herbs."),
            _item("gulab-jamun", "Gulab Jamun", "Desserts", 9900, "photo-1578985545062-69928b1d9587", "Soft milk dumplings in a cardamom sugar syrup."),
        ),
    ),
    _restaurant(
        "demo-burger-bar", "Demo Burger Bar", "American", 30, "4.9", 12.9680, 77.6000,
        "photo-1568901346375-23c9450c58cd",
        (
            _item("classic-veg-burger", "Classic Veg Burger", "Burgers", 17900, "photo-1568901346375-23c9450c58cd", "Grilled vegetable patty with lettuce and house sauce."),
            _item("cheese-burger", "Cheese Burger", "Burgers", 21900, "photo-1568901346375-23c9450c58cd", "A crisp-edged patty with cheddar and pickles."),
            _item("crispy-chicken-burger", "Crispy Chicken Burger", "Burgers", 24900, "photo-1568901346375-23c9450c58cd", "Crunchy chicken, slaw, and a pepper mayonnaise."),
            _item("peri-peri-fries", "Peri-Peri Fries", "Sides", 11900, "photo-1551024506-0bccd828d307", "Golden fries tossed in a mild peri-peri seasoning."),
            _item("garden-salad", "Garden Salad", "Sides", 13900, "photo-1540189549336-e6e99c3679fe", "A fresh mix of greens, tomato, cucumber, and dressing."),
            _item("chocolate-brownie", "Chocolate Brownie", "Desserts", 14900, "photo-1565958011703-44f9829ba187", "A rich chocolate brownie served as a single portion."),
        ),
    ),
    _restaurant(
        "demo-pizza-kitchen", "Demo Pizza Kitchen", "Italian", 30, "4.8", 12.9716, 77.5946,
        "photo-1565299624946-b28f40a0ae38",
        (
            _item("margherita-pizza", "Margherita Pizza", "Pizza", 29900, "photo-1565299624946-b28f40a0ae38", "Tomato, mozzarella, and basil on a hand-stretched base."),
            _item("farmhouse-pizza", "Farmhouse Pizza", "Pizza", 35900, "photo-1565299624946-b28f40a0ae38", "A vegetable-topped pizza with peppers, onion, and olives."),
            _item("paneer-tikka-pizza", "Paneer Tikka Pizza", "Pizza", 37900, "photo-1565299624946-b28f40a0ae38", "Tandoori paneer, peppers, and a creamy spiced sauce."),
            _item("garlic-bread", "Herb Garlic Bread", "Sides", 14900, "photo-1509440159596-0249088772ff", "Oven-baked bread with garlic butter and herbs."),
            _item("lemon-soda", "Fresh Lemon Soda", "Beverages", 9900, "photo-1511920170033-f8396924c348", "Fresh lemon with chilled soda, served sweet or salted."),
            _item("tiramisu-cup", "Tiramisu Cup", "Desserts", 16900, "photo-1486427944299-d1955d23e34d", "Coffee-soaked sponge layered with mascarpone cream."),
        ),
    ),
    _restaurant(
        "demo-south-tiffin", "Demo South Indian Tiffin", "South Indian", 25, "4.6", 12.9650, 77.5900,
        "photo-1630384060421-cb20d0e0649d",
        (
            _item("masala-dosa", "Masala Dosa", "Dosa", 14900, "photo-1630384060421-cb20d0e0649d", "Crisp rice crepe filled with spiced potato, with chutneys and sambar."),
            _item("idli-vada-combo", "Idli Vada Combo", "Breakfast", 13900, "photo-1668236543090-82eba5ee5976", "Steamed idlis and a golden medu vada with sambar."),
            _item("ghee-podi-idli", "Ghee Podi Idli", "Breakfast", 12900, "photo-1668236543090-82eba5ee5976", "Soft idli tossed in ghee and house podi."),
            _item("plain-dosa", "Plain Dosa", "Dosa", 11900, "photo-1630384060421-cb20d0e0649d", "Thin, golden dosa served with coconut chutney and sambar."),
            _item("filter-coffee", "Filter Coffee", "Beverages", 6500, "photo-1495474472287-4d71bcdd2085", "South Indian filter coffee with milk."),
            _item("kesari-bath", "Kesari Bath", "Desserts", 8900, "photo-1486427944299-d1955d23e34d", "Warm semolina sweet with saffron and cashews."),
        ),
    ),
    _restaurant(
        "demo-punjabi-kitchen", "Demo Punjabi Kitchen", "North Indian", 35, "4.5", 12.9800, 77.6100,
        "photo-1603894584373-5ac82b2ae398",
        (
            _item("paneer-butter-masala", "Paneer Butter Masala", "Curries", 25900, "photo-1603894584373-5ac82b2ae398", "Paneer in a tomato and cream gravy with warming spices."),
            _item("dal-makhani", "Dal Makhani", "Curries", 22900, "photo-1603894584373-5ac82b2ae398", "Slow-cooked black lentils finished with butter."),
            _item("chole-bhature", "Chole Bhature", "North Indian", 21900, "photo-1546833999-b9f581a1996d", "Spiced chickpeas with two soft, fluffy bhature."),
            _item("butter-naan", "Butter Naan", "Breads", 5900, "photo-1509440159596-0249088772ff", "Tandoor-baked naan brushed with butter."),
            _item("jeera-rice", "Jeera Rice", "Rice", 13900, "photo-1511690743698-d9d85f2fbf38", "Steamed basmati rice tempered with cumin."),
            _item("mango-lassi", "Mango Lassi", "Beverages", 11900, "photo-1540189549336-e6e99c3679fe", "Yogurt blended with mango and a touch of cardamom."),
        ),
    ),
    _restaurant(
        "demo-wok-and-bowl", "Demo Wok & Bowl", "Chinese", 35, "4.7", 12.9580, 77.6010,
        "photo-1569718212165-3a8278d5f624",
        (
            _item("veg-hakka-noodles", "Veg Hakka Noodles", "Noodles", 19900, "photo-1569718212165-3a8278d5f624", "Wok-tossed noodles with vegetables and a light soy sauce."),
            _item("chicken-fried-rice", "Chicken Fried Rice", "Rice", 23900, "photo-1603133872878-684f208fb84b", "Wok-fried rice with chicken, egg, and spring onion."),
            _item("chilli-paneer", "Chilli Paneer", "Starters", 22900, "photo-1512058564366-18510be2db19", "Crisp paneer tossed with peppers in a tangy sauce."),
            _item("veg-spring-rolls", "Vegetable Spring Rolls", "Starters", 15900, "photo-1601050690597-df0568f70950", "Crisp rolls filled with seasoned vegetables."),
            _item("veg-manchurian", "Veg Manchurian", "Starters", 18900, "photo-1512058564366-18510be2db19", "Vegetable dumplings in a savory Indo-Chinese sauce."),
            _item("hot-sour-soup", "Hot and Sour Soup", "Soups", 12900, "photo-1585032226651-759b368d7246", "A warming soup with mushrooms, vegetables, and pepper."),
        ),
    ),
    _restaurant(
        "demo-bean-and-bloom", "Demo Bean & Bloom Cafe", "Cafe", 25, "4.8", 12.9690, 77.5820,
        "photo-1501339847302-ac426a4a7cbb",
        (
            _item("cappuccino", "Cappuccino", "Coffee", 14900, "photo-1495474472287-4d71bcdd2085", "Espresso with steamed milk and a soft foam finish."),
            _item("iced-latte", "Iced Latte", "Coffee", 16900, "photo-1511920170033-f8396924c348", "Chilled espresso with milk over ice."),
            _item("grilled-cheese-sandwich", "Grilled Cheese Sandwich", "Sandwiches", 19900, "photo-1528735602780-2552fd46c7af", "Toasted sourdough with melted cheese and tomato."),
            _item("avocado-toast", "Avocado Toast", "Breakfast", 22900, "photo-1540189549336-e6e99c3679fe", "Smashed avocado on toast with lemon and herbs."),
            _item("blueberry-muffin", "Blueberry Muffin", "Bakery", 11900, "photo-1555507036-ab1f4038808a", "A soft muffin baked with blueberries."),
            _item("chocolate-cookie", "Chocolate Cookie", "Desserts", 7900, "photo-1551024506-0bccd828d307", "A freshly baked cookie with dark chocolate pieces."),
        ),
    ),
    _restaurant(
        "demo-sweet-crumbs", "Demo Sweet Crumbs", "Desserts", 30, "4.6", 12.9760, 77.5850,
        "photo-1578985545062-69928b1d9587",
        (
            _item("chocolate-truffle-cake", "Chocolate Truffle Cake", "Cakes", 18900, "photo-1578985545062-69928b1d9587", "Chocolate sponge layered with smooth truffle ganache."),
            _item("baked-cheesecake", "Baked Cheesecake", "Cakes", 22900, "photo-1486427944299-d1955d23e34d", "Creamy baked cheesecake with a buttery biscuit base."),
            _item("gulab-jamun-dessert", "Gulab Jamun", "Indian Sweets", 9900, "photo-1578985545062-69928b1d9587", "Milk dumplings soaked in a light cardamom syrup."),
            _item("rasmalai", "Rasmalai", "Indian Sweets", 12900, "photo-1486427944299-d1955d23e34d", "Soft cottage-cheese patties in chilled saffron milk."),
            _item("classic-donut", "Classic Glazed Donut", "Pastries", 8900, "photo-1551024506-0bccd828d307", "A soft donut finished with a simple sugar glaze."),
            _item("brownie-sundae", "Brownie Sundae", "Ice Cream", 17900, "photo-1565958011703-44f9829ba187", "Chocolate brownie served with a scoop of vanilla ice cream."),
        ),
    ),
    _restaurant(
        "demo-bangalore-bakehouse", "Demo Bangalore Bakehouse", "Bakery", 30, "4.8", 12.9630, 77.6150,
        "photo-1509440159596-0249088772ff",
        (
            _item("butter-croissant", "Butter Croissant", "Pastries", 12900, "photo-1555507036-ab1f4038808a", "Flaky, golden pastry baked with butter."),
            _item("sourdough-loaf", "Sourdough Loaf", "Bread", 28900, "photo-1509440159596-0249088772ff", "Slow-fermented loaf with a crisp crust."),
            _item("chocolate-muffin", "Chocolate Muffin", "Muffins", 10900, "photo-1555507036-ab1f4038808a", "Soft cocoa muffin with chocolate chunks."),
            _item("cinnamon-roll", "Cinnamon Roll", "Pastries", 14900, "photo-1530610476181-d83430b64dcd", "Spiced sweet roll with a light icing."),
            _item("multigrain-bread", "Multigrain Bread", "Bread", 19900, "photo-1509440159596-0249088772ff", "Sliced loaf with a mix of seeds and grains."),
            _item("oat-cookie", "Oat and Raisin Cookie", "Cookies", 7900, "photo-1551024506-0bccd828d307", "A chewy oat cookie with raisins."),
        ),
    ),
    _restaurant(
        "demo-coastal-spice", "Demo Coastal Spice Kitchen", "South Indian", 40, "4.7", 12.9550, 77.6250,
        "photo-1546833999-b9f581a1996d",
        (
            _item("mangalorean-chicken", "Mangalorean Chicken Curry", "Curries", 29900, "photo-1603894584373-5ac82b2ae398", "Chicken curry with coastal spices and roasted coconut."),
            _item("neer-dosa", "Neer Dosa", "Dosa", 12900, "photo-1630384060421-cb20d0e0649d", "Light, thin rice crepes served with coconut chutney."),
            _item("fish-fry", "Coastal Fish Fry", "Starters", 32900, "photo-1512058564366-18510be2db19", "Pan-fried fish with a house coastal spice rub."),
            _item("veg-kori-rotti", "Vegetable Kori Rotti", "South Indian", 24900, "photo-1546833999-b9f581a1996d", "Crisp rice wafers with a gently spiced vegetable curry."),
            _item("sol-kadhi", "Sol Kadhi", "Beverages", 9900, "photo-1540189549336-e6e99c3679fe", "A chilled kokum and coconut drink."),
            _item("payasa", "Coconut Payasa", "Desserts", 11900, "photo-1486427944299-d1955d23e34d", "A warm coconut milk pudding with cardamom."),
        ),
    ),
    _restaurant(
        "demo-delhi-curry-house", "Demo Delhi Curry House", "North Indian", 35, "4.5", 12.9850, 77.5950,
        "photo-1603894584373-5ac82b2ae398",
        (
            _item("butter-chicken", "Butter Chicken", "Curries", 31900, "photo-1603894584373-5ac82b2ae398", "Tandoori chicken in a tomato and butter gravy."),
            _item("dal-tadka", "Dal Tadka", "Curries", 19900, "photo-1603894584373-5ac82b2ae398", "Yellow lentils finished with cumin and garlic tempering."),
            _item("paneer-tikka", "Paneer Tikka", "Starters", 23900, "photo-1546833999-b9f581a1996d", "Marinated paneer grilled with peppers and onion."),
            _item("tandoori-roti", "Tandoori Roti", "Breads", 4500, "photo-1509440159596-0249088772ff", "Whole-wheat flatbread baked in a tandoor."),
            _item("veg-pulao", "Vegetable Pulao", "Rice", 18900, "photo-1511690743698-d9d85f2fbf38", "Basmati rice cooked with vegetables and whole spices."),
            _item("kheer", "Rice Kheer", "Desserts", 10900, "photo-1486427944299-d1955d23e34d", "Slow-cooked rice pudding with cardamom."),
        ),
    ),
    _restaurant(
        "demo-noodle-garden", "Demo Noodle Garden", "Chinese", 35, "4.6", 12.9520, 77.6050,
        "photo-1585032226651-759b368d7246",
        (
            _item("schezwan-noodles", "Schezwan Noodles", "Noodles", 20900, "photo-1569718212165-3a8278d5f624", "Wok-tossed noodles with vegetables and a warming chilli sauce."),
            _item("veg-fried-rice", "Vegetable Fried Rice", "Rice", 18900, "photo-1603133872878-684f208fb84b", "Seasoned rice wok-fried with vegetables and spring onion."),
            _item("chicken-dumplings", "Chicken Dumplings", "Dim Sum", 22900, "photo-1601050690597-df0568f70950", "Steamed dumplings filled with seasoned chicken."),
            _item("crispy-chilli-potato", "Crispy Chilli Potato", "Starters", 17900, "photo-1512058564366-18510be2db19", "Crisp potato tossed with peppers and a tangy glaze."),
            _item("chicken-manchurian", "Chicken Manchurian", "Starters", 26900, "photo-1512058564366-18510be2db19", "Chicken bites in a savory Indo-Chinese sauce."),
            _item("veg-clear-soup", "Vegetable Clear Soup", "Soups", 11900, "photo-1585032226651-759b368d7246", "Light broth with vegetables, greens, and spring onion."),
        ),
    ),
)
