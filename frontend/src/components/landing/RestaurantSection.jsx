import { ArrowRight, Clock3, MapPin, Search, SearchX, Star, Store } from "lucide-react";
import { Link } from "react-router-dom";
import FoodImage from "../FoodImage.jsx";

function RestaurantCard({ restaurant }) {
  return (
    <article className="restaurant-card">
      <Link
        aria-label={`View ${restaurant.name} restaurant and menu`}
        className="restaurant-card-link"
        to={`/restaurants/${restaurant.id}`}
      >
        <div aria-hidden="true" className="restaurant-card-art">
          {restaurant.image_url ? (
            <FoodImage alt={`${restaurant.name} restaurant`} className="restaurant-card-photo" src={restaurant.image_url} />
          ) : (
            <>
              <span className="restaurant-art-orbit restaurant-art-orbit-one" />
              <span className="restaurant-art-orbit restaurant-art-orbit-two" />
              <span className="restaurant-art-icon"><Store size={24} /></span>
            </>
          )}
          <span className="restaurant-art-label">On Tomato Live</span>
        </div>
        <div className="restaurant-card-content">
          <div className="restaurant-card-title-row">
            <h3>{restaurant.name}</h3>
            <ArrowRight aria-hidden="true" className="restaurant-card-arrow" size={19} />
          </div>
          <div className="restaurant-card-meta">
            <span><MapPin aria-hidden="true" size={15} /> {restaurant.cuisine || "Local restaurant"}</span>
            {restaurant.delivery_estimate_minutes ? (
              <span aria-label={`Estimated delivery about ${restaurant.delivery_estimate_minutes} minutes`}>
                <Clock3 aria-hidden="true" size={15} /> ~{restaurant.delivery_estimate_minutes} min
              </span>
            ) : null}
          </div>
          {restaurant.rating_source === "sample" && restaurant.rating != null ? (
            <span
              aria-label={`Sample rating: ${restaurant.rating.toFixed(1)} out of 5`}
              className="restaurant-rating"
            >
              <Star aria-hidden="true" fill="currentColor" size={14} />
              {restaurant.rating.toFixed(1)} <span>Sample</span>
            </span>
          ) : restaurant.rating == null || restaurant.review_count === 0 ? (
            <span className="restaurant-rating-empty">No ratings yet</span>
          ) : (
            <span aria-label={`${restaurant.rating} out of 5 from ${restaurant.review_count} reviews`} className="restaurant-rating">
              <Star aria-hidden="true" fill="currentColor" size={14} />
              {restaurant.rating.toFixed(1)} <span>({restaurant.review_count})</span>
            </span>
          )}
          <span className="restaurant-menu-link">Explore menu</span>
        </div>
      </Link>
    </article>
  );
}

function RestaurantSkeleton() {
  return (
    <div aria-hidden="true" className="restaurant-grid">
      {[0, 1, 2].map((item) => (
        <div className="restaurant-skeleton" key={item}>
          <div className="skeleton-block skeleton-art" />
          <div className="skeleton-block skeleton-title" />
          <div className="skeleton-block skeleton-line" />
        </div>
      ))}
    </div>
  );
}

export default function RestaurantSection({
  restaurants,
  loading,
  error,
  searchValue,
  onSearchChange,
  onRetry,
}) {
  const normalizedSearch = searchValue.trim().toLocaleLowerCase();
  const visibleRestaurants = restaurants.filter((restaurant) =>
    restaurant.name.toLocaleLowerCase().includes(normalizedSearch),
  );

  return (
    <section aria-labelledby="restaurants-heading" className="restaurant-section section-pad" id="restaurants">
      <div className="section-heading-row">
        <div>
          <p className="eyebrow">Find your next favourite</p>
          <h2 id="restaurants-heading">Discover Your Next Favourite</h2>
          <p className="section-intro">
            Local places to love, pulled straight from the Tomato Live restaurant list.
          </p>
        </div>
        <Link className="text-link" to="/#restaurants">
          View all restaurants <ArrowRight aria-hidden="true" size={17} />
        </Link>
      </div>

      <div className="restaurant-toolbar">
        <label className="restaurant-filter">
          <Search aria-hidden="true" size={18} />
          <span className="sr-only">Filter restaurants by name</span>
          <input
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search by restaurant name"
            type="search"
            value={searchValue}
          />
        </label>
        <p className="restaurant-count" aria-live="polite">
          {loading ? "Finding restaurants…" : `${visibleRestaurants.length} ${visibleRestaurants.length === 1 ? "restaurant" : "restaurants"}`}
        </p>
      </div>

      {loading ? <RestaurantSkeleton /> : null}

      {!loading && error ? (
        <div className="restaurant-state" role="alert">
          <span className="state-icon"><Store aria-hidden="true" size={24} /></span>
          <h3>We couldn’t load restaurants just now</h3>
          <p>{error}</p>
          <button className="button button-primary" onClick={onRetry} type="button">Try again</button>
        </div>
      ) : null}

      {!loading && !error && restaurants.length === 0 ? (
        <div className="restaurant-state">
          <span className="state-icon"><Store aria-hidden="true" size={24} /></span>
          <h3>Good things are coming</h3>
          <p>There aren’t any restaurants listed yet. Check back soon for local favourites.</p>
        </div>
      ) : null}

      {!loading && !error && restaurants.length > 0 && visibleRestaurants.length > 0 ? (
        <div className="restaurant-grid">
          {visibleRestaurants.map((restaurant) => (
            <RestaurantCard key={restaurant.id} restaurant={restaurant} />
          ))}
        </div>
      ) : null}

      {!loading && !error && restaurants.length > 0 && visibleRestaurants.length === 0 ? (
        <div className="restaurant-state restaurant-state-compact" role="status">
          <span className="state-icon"><SearchX aria-hidden="true" size={24} /></span>
          <h3>No matches for “{searchValue.trim()}”</h3>
          <p>Try another restaurant name or clear your search.</p>
          <button className="button button-outline" onClick={() => onSearchChange("")} type="button">
            Clear search
          </button>
        </div>
      ) : null}
    </section>
  );
}
