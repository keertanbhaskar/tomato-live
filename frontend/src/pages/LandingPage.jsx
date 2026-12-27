import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import CategorySection from "../components/landing/CategorySection.jsx";
import FeaturesSection from "../components/landing/FeaturesSection.jsx";
import FinalCTASection from "../components/landing/FinalCTASection.jsx";
import HeroSection from "../components/landing/HeroSection.jsx";
import HowItWorksSection from "../components/landing/HowItWorksSection.jsx";
import LiveTrackingSection from "../components/landing/LiveTrackingSection.jsx";
import RestaurantSection from "../components/landing/RestaurantSection.jsx";
import SiteFooter from "../components/landing/SiteFooter.jsx";
import SiteHeader from "../components/landing/SiteHeader.jsx";
import { getRestaurants } from "../services/api.js";

export default function LandingPage({ session, onLogout }) {
  const [restaurants, setRestaurants] = useState([]);
  const [searchValue, setSearchValue] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const location = useLocation();

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");

    getRestaurants({ signal: controller.signal })
      .then(setRestaurants)
      .catch((caught) => {
        if (controller.signal.aborted) return;
        setError(caught.message || "Please try again in a moment.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [reloadKey]);

  useEffect(() => {
    if (location.pathname !== "/" || !location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    if (target) {
      const scroll = () => target.scrollIntoView?.({ behavior: "smooth" });
      if (typeof window.requestAnimationFrame === "function") {
        window.requestAnimationFrame(scroll);
      } else {
        scroll();
      }
    }
  }, [location.hash, location.pathname]);

  function searchRestaurants(value) {
    setSearchValue(value.trim());
    document.getElementById("restaurants")?.scrollIntoView?.({ behavior: "smooth" });
  }

  return (
    <div className="landing-page">
      <SiteHeader session={session} onLogout={onLogout} />
      <main>
        <div className="landing-container">
          <HeroSection
            onSearch={searchRestaurants}
            onSearchChange={setSearchValue}
            searchValue={searchValue}
          />
          <RestaurantSection
            error={error}
            loading={loading}
            onRetry={() => setReloadKey((key) => key + 1)}
            onSearchChange={setSearchValue}
            restaurants={restaurants}
            searchValue={searchValue}
          />
          <CategorySection />
          <HowItWorksSection />
          <LiveTrackingSection />
          <FeaturesSection />
          <FinalCTASection />
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
