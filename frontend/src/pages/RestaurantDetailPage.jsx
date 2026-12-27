import { useEffect, useState } from "react";
import { ArrowLeft, Clock3, MapPin, Star, Utensils } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import FoodImage from "../components/FoodImage.jsx";
import SiteFooter from "../components/landing/SiteFooter.jsx";
import SiteHeader from "../components/landing/SiteHeader.jsx";
import { getMenu, getRestaurants } from "../services/api.js";
import { formatPaise } from "../utils/money.js";

export default function RestaurantDetailPage({ session, onLogout }) {
  const { restaurantId } = useParams();
  const [restaurant, setRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");

    Promise.all([
      getRestaurants({ signal: controller.signal }),
      getMenu(restaurantId, { signal: controller.signal }),
    ])
      .then(([restaurants, items]) => {
        if (!Array.isArray(items)) {
          throw new Error("The restaurant service returned an unexpected response.");
        }
        setRestaurant(restaurants.find((item) => item.id === restaurantId) || null);
        setMenu(items);
      })
      .catch((caught) => {
        if (controller.signal.aborted) return;
        setError(caught.message || "Please try again in a moment.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [restaurantId, reloadKey]);

  return (
    <div className="landing-page">
      <SiteHeader session={session} onLogout={onLogout} />
      <main className="restaurant-detail-page">
        <div className="detail-container">
          <Link className="detail-back-link" to="/#restaurants">
            <ArrowLeft aria-hidden="true" size={17} /> Back to restaurants
          </Link>

          {loading ? (
            <div aria-label="Loading restaurant menu" className="detail-loading" role="status">
              <span className="skeleton-block skeleton-title" />
              <span className="skeleton-block skeleton-line" />
              <span className="skeleton-block skeleton-menu-row" />
              <span className="skeleton-block skeleton-menu-row" />
            </div>
          ) : null}

          {!loading && error ? (
            <div className="detail-state" role="alert">
              <h1>We couldn’t load this menu</h1>
              <p>{error}</p>
              <button className="button button-primary" onClick={() => setReloadKey((key) => key + 1)} type="button">
                Try again
              </button>
            </div>
          ) : null}

          {!loading && !error && !restaurant ? (
            <div className="detail-state">
              <h1>Restaurant not found</h1>
              <p>This restaurant isn’t in the current Tomato Live listing.</p>
              <Link className="button button-primary" to="/#restaurants">Explore restaurants</Link>
            </div>
          ) : null}

          {!loading && !error && restaurant ? (
            <>
              <section className="detail-heading">
                <FoodImage alt={`${restaurant.name} restaurant`} className="detail-cover-image" src={restaurant.image_url} />
                <span className="detail-icon"><Utensils aria-hidden="true" size={27} /></span>
                <p className="eyebrow">Tomato Live restaurant</p>
                <h1>{restaurant.name}</h1>
                <div className="detail-meta">
                  <span><MapPin aria-hidden="true" size={16} /> {restaurant.cuisine || "Local restaurant"}</span>
                  {restaurant.delivery_estimate_minutes ? (
                    <span aria-label={`Estimated delivery about ${restaurant.delivery_estimate_minutes} minutes`}>
                      <Clock3 aria-hidden="true" size={16} /> ~{restaurant.delivery_estimate_minutes} min
                    </span>
                  ) : null}
                  {restaurant.rating_source === "sample" && restaurant.rating != null ? (
                    <span aria-label={`Sample rating: ${restaurant.rating.toFixed(1)} out of 5`}>
                      <Star aria-hidden="true" fill="currentColor" size={15} /> {restaurant.rating.toFixed(1)} <span>Sample</span>
                    </span>
                  ) : restaurant.rating == null || restaurant.review_count === 0 ? (
                    <span>No ratings yet</span>
                  ) : (
                    <span aria-label={`${restaurant.rating} out of 5 from ${restaurant.review_count} reviews`}>
                      <Star aria-hidden="true" fill="currentColor" size={15} /> {restaurant.rating.toFixed(1)} ({restaurant.review_count})
                    </span>
                  )}
                </div>
              </section>

              <section aria-labelledby="menu-heading" className="menu-panel">
                <div className="menu-panel-heading">
                  <div>
                    <p className="eyebrow">Made fresh, ordered your way</p>
                    <h2 id="menu-heading">Menu</h2>
                  </div>
                  {menu.length > 0 ? <span>{menu.length} {menu.length === 1 ? "item" : "items"}</span> : null}
                </div>
                {menu.length > 0 ? (
                  <ul className="menu-list">
                    {menu.map((item) => (
                      <li className="menu-item" key={item.id}>
                        <FoodImage alt={item.name} className="menu-item-image" src={item.image_url} />
                        <div>
                          <h3>{item.name}</h3>
                          {item.category ? <span className="menu-item-category">{item.category}</span> : null}
                          {item.description ? <p>{item.description}</p> : null}
                        </div>
                        <strong>{formatPaise(item.price_paise)}</strong>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="menu-empty">This restaurant hasn’t added available menu items yet.</p>
                )}
                <div className="menu-signin-note">
                  <p>{session?.role === "customer" ? "Ready to order? Add dishes from this menu to your cart." : "Ready to order? Sign in with a customer account to continue."}</p>
                  <Link className="text-link" to={session?.role === "customer" ? `/app?restaurant=${restaurant.id}` : "/login"}>
                    {session?.role === "customer" ? "Start your order" : "Log in to order"}
                  </Link>
                </div>
              </section>
            </>
          ) : null}
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
