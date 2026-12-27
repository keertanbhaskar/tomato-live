import { useState } from "react";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import TomatoMark from "./TomatoMark.jsx";

const sectionLinks = [
  { label: "Explore restaurants", href: "/#restaurants", section: "restaurants" },
  { label: "How it works", href: "/#how-it-works", section: "how-it-works" },
  { label: "About us", href: "/#why-tomato", section: "why-tomato" },
];

export default function SiteHeader({ session, onLogout }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="site-header">
      <div className="site-header-inner">
        <Link className="brand-lockup" to="/" aria-label="Tomato Live home" onClick={closeMenu}>
          <TomatoMark className="brand-mark" />
          <span>Tomato <span className="brand-live">Live</span></span>
        </Link>

        <button
          aria-controls="primary-navigation"
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          className="mobile-menu-toggle"
          onClick={() => setMenuOpen((open) => !open)}
          type="button"
        >
          {menuOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
        </button>

        <nav
          aria-label="Primary navigation"
          className={`site-nav${menuOpen ? " site-nav-open" : ""}`}
          id="primary-navigation"
        >
          <Link
            aria-current={location.pathname === "/" && !location.hash ? "page" : undefined}
            className={`site-nav-link${location.pathname === "/" && !location.hash ? " is-active" : ""}`}
            onClick={closeMenu}
            to="/"
          >
            Home
          </Link>
          {sectionLinks.map(({ label, href, section }) => (
            <Link
              aria-current={location.hash === `#${section}` ? "location" : undefined}
              className={`site-nav-link${location.hash === `#${section}` ? " is-active" : ""}`}
              key={section}
              onClick={closeMenu}
              to={href}
            >
              {label}
            </Link>
          ))}
          <div className="mobile-nav-actions">
            {session ? (
              <>
                <Link className="button button-outline" onClick={closeMenu} to="/app">
                  My workspace
                </Link>
                <button className="button button-text" onClick={() => { closeMenu(); onLogout(); }} type="button">
                  Log out
                </button>
              </>
            ) : (
              <>
                <Link className="button button-text" onClick={closeMenu} to="/login">
                  Log in
                </Link>
                <Link className="button button-primary" onClick={closeMenu} to="/register">
                  Sign up <ArrowUpRight aria-hidden="true" size={16} />
                </Link>
              </>
            )}
          </div>
        </nav>

        <div className="header-actions">
          {session ? (
            <>
              <Link className="button button-outline" to="/app">My workspace</Link>
              <button className="button button-text" onClick={onLogout} type="button">Log out</button>
            </>
          ) : (
            <>
              <Link className="button button-text" to="/login">Log in</Link>
              <Link className="button button-primary" to="/register">
                Sign up <ArrowUpRight aria-hidden="true" size={16} />
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
