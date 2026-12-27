import { ArrowRight, MapPin, Search, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

const heroImage =
  "https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=1200&q=80";

export default function HeroSection({ searchValue, onSearchChange, onSearch }) {
  function submitSearch(event) {
    event.preventDefault();
    onSearch(searchValue);
  }

  return (
    <section aria-labelledby="hero-heading" className="hero-section">
      <div className="hero-copy">
        <p className="eyebrow"><span className="eyebrow-dot" /> Good food, right around the corner</p>
        <h1 id="hero-heading">
          Good Food.<br />
          Great Mood.<br />
          <span>Delivered Live.</span>
        </h1>
        <p className="hero-description">
          Discover amazing local restaurants, order your favourites and follow every delivery in real time.
        </p>
        <div className="hero-location">
          <MapPin aria-hidden="true" size={17} />
          <span>Serving Bengaluru</span>
        </div>
        <form className="hero-search" onSubmit={submitSearch} role="search">
          <label className="sr-only" htmlFor="hero-restaurant-search">Search restaurants by name</label>
          <Search aria-hidden="true" className="hero-search-icon" size={19} />
          <input
            autoComplete="off"
            id="hero-restaurant-search"
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search restaurants"
            type="search"
            value={searchValue}
          />
          <button aria-label="Search restaurants" className="hero-search-button" type="submit">
            <ArrowRight aria-hidden="true" size={19} />
          </button>
        </form>
        <div className="hero-actions">
          <Link className="button button-primary button-large" to="/#restaurants">
            Explore restaurants <ArrowRight aria-hidden="true" size={18} />
          </Link>
          <Link className="button button-text button-large" to="/#how-it-works">
            How it works
          </Link>
        </div>
      </div>

      <div className="hero-visual">
        <div className="hero-photo">
          <img
            alt="A generous table of freshly prepared food"
            fetchPriority="high"
            height="900"
            onError={(event) => { event.currentTarget.hidden = true; }}
            src={heroImage}
            width="1200"
          />
          <div className="hero-photo-shade" />
          <div className="hero-photo-caption">
            <span className="caption-kicker">Made for the moment</span>
            <span>Something delicious is closer than you think.</span>
          </div>
        </div>
        <div className="hero-tracking-note">
          <span className="tracking-note-icon"><MapPin aria-hidden="true" size={18} /></span>
          <span><strong>Follow every delivery</strong><small>Updates from prep to doorstep</small></span>
          <span className="tracking-live-dot" aria-label="Live tracking available" />
        </div>
        <div aria-hidden="true" className="hero-stamp">
          <span>LOCAL</span>
          <span>LOVE</span>
          <span className="stamp-star"><Sparkles aria-hidden="true" size={12} /></span>
        </div>
      </div>
    </section>
  );
}
