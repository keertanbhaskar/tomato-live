import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import HealthStatus from "../HealthStatus.jsx";
import TomatoMark from "./TomatoMark.jsx";

export default function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-main">
        <div className="footer-brand-column">
          <Link className="brand-lockup brand-lockup-light" to="/">
            <TomatoMark className="brand-mark" />
            <span>Tomato <span className="brand-live">Live</span></span>
          </Link>
          <p>Good food from local restaurants, with delivery updates you can follow.</p>
        </div>

        <div className="footer-link-column">
          <h2>Explore</h2>
          <Link to="/#restaurants">Restaurants</Link>
          <Link to="/#how-it-works">How it works</Link>
          <Link to="/#why-tomato">About Tomato Live</Link>
        </div>

        <div className="footer-link-column">
          <h2>Your account</h2>
          <Link to="/login">Log in</Link>
          <Link to="/register">Create account <ArrowUpRight aria-hidden="true" size={14} /></Link>
        </div>

        <div className="footer-health">
          <HealthStatus />
        </div>
      </div>
      <div className="footer-bottom">
        <span>© {new Date().getFullYear()} Tomato Live</span>
        <span>Made for the love of good food.</span>
      </div>
    </footer>
  );
}
