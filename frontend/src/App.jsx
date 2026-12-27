import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import CustomerOrderScreen from "./components/workspace/CustomerOrderScreen.jsx";
import RestaurantManagerScreen from "./components/workspace/RestaurantManagerScreen.jsx";
import LandingPage from "./pages/LandingPage.jsx";
import RestaurantDetailPage from "./pages/RestaurantDetailPage.jsx";
import { formatPaise } from "./utils/money.js";
import {
  acceptRiderOffer,
  getAdminOverview,
  getAdminRiders,
  getAdminOrders,
  getRiderOffers,
  login,
  register,
  riderLocation,
  restaurantAccept,
  restaurantReady,
  riderDelivered,
  riderPickedUp,
  rejectRiderOffer,
} from "./services/api.js";

const fieldClass = "mt-2 w-full border border-line bg-ink px-3 py-2 text-white";
const CityView = lazy(() =>
  import.meta.env.PROD
    ? import("./three/CityViewPlaceholder.jsx")
    : import("./three/CityView.jsx")
);

function Nav({ session, onLogout }) {
  return (
    <header className="dashboard-header">
      <Link className="dashboard-brand" to="/">Tomato Live</Link>
      <nav aria-label="Workspace navigation" className="dashboard-nav">
        <span className="text-sm text-quiet">{session.role}</span>
        <Link className="border border-line px-3 py-2" to="/">Home</Link>
        <button className="border border-line px-3 py-2" onClick={onLogout} type="button">Log out</button>
      </nav>
    </header>
  );
}

function AuthScreen({ onSession, mode }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    try {
      const result =
        mode === "login"
          ? await login({ email: payload.email, password: payload.password })
          : await register({
              email: payload.email,
              password: payload.password,
              role: "customer",
              name: payload.name,
              phone: payload.phone,
            });
      localStorage.setItem("tomato_access_token", result.access_token);
      onSession(result);
      navigate("/app", { replace: true });
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <header className="auth-header">
        <Link className="auth-brand" to="/">Tomato Live</Link>
        <Link className="auth-home-link" to="/">Back to home</Link>
      </header>
      <main className="auth-main">
        <section aria-labelledby="auth-heading" className="auth-card">
          <p className="auth-eyebrow">Tomato Live</p>
          <h1 id="auth-heading">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p className="auth-description">
            {mode === "login" ? "Sign in to continue to your workspace." : "A better meal is just around the corner."}
          </p>
          <div aria-label="Account access" className="auth-switch">
            <Link aria-current={mode === "login" ? "page" : undefined} className={mode === "login" ? "is-selected" : ""} to="/login">
              Log in
            </Link>
            <Link aria-current={mode === "register" ? "page" : undefined} className={mode === "register" ? "is-selected" : ""} to="/register">
              Sign up
            </Link>
          </div>
          <form onSubmit={submit}>
            {mode === "register" ? (
              <>
                <label className="auth-field">Name<input autoComplete="name" name="name" required /></label>
                <label className="auth-field">Phone number<input autoComplete="tel" name="phone" placeholder="+91 98765 43210" required type="tel" /></label>
              </>
            ) : null}
            <label className="auth-field">Email<input autoComplete="email" name="email" type="email" required /></label>
            <label className="auth-field">Password<input autoComplete={mode === "login" ? "current-password" : "new-password"} name="password" type="password" minLength={mode === "register" ? 12 : 8} required /></label>
            {error ? <p className="auth-error" role="alert">{error}</p> : null}
            <button className="button button-primary auth-submit" disabled={busy} type="submit">
              {busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}
            </button>
          </form>
          <p className="auth-terms">By continuing, you agree to use Tomato Live responsibly.</p>
        </section>
      </main>
    </div>
  );
}

function RestaurantOperations() {
  const [orderId, setOrderId] = useState("");
  const [message, setMessage] = useState("");

  async function action(updateOrder) {
    try {
      await updateOrder(orderId);
      setMessage("Order state updated.");
    } catch (caught) {
      setMessage(caught.message);
    }
  }

  return (
    <section className="mt-6 border border-line bg-panel p-6">
      <h2 className="text-xl font-semibold text-white">Restaurant order operations</h2>
      <label className="mt-5 block text-sm">Order UUID<input className={fieldClass} value={orderId} onChange={(event) => setOrderId(event.target.value)} /></label>
      <div className="mt-5 flex gap-3">
        <button className="border border-line px-4 py-3" onClick={() => action(restaurantAccept)} type="button">Accept</button>
        <button className="border border-line px-4 py-3" onClick={() => action(restaurantReady)} type="button">Mark ready</button>
      </div>
      {message ? <p className="mt-4" role="status">{message}</p> : null}
    </section>
  );
}

function RiderScreen() {
  const [offers, setOffers] = useState([]);
  const [orderId, setOrderId] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const load = () => getRiderOffers().then(setOffers).catch((caught) => setMessage(caught.message));
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  async function ping() {
    if (!navigator.geolocation) {
      setMessage("Browser geolocation is unavailable.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          await riderLocation({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            is_online: true,
          });
          setMessage("Location ping sent.");
        } catch (caught) {
          setMessage(caught.message);
        }
      },
      () => setMessage("Location permission was not granted."),
      { enableHighAccuracy: true, maximumAge: 5000 },
    );
  }

  async function offerAction(id, action) {
    try {
      await action(id);
      setOffers((current) => current.filter((offer) => offer.id !== id));
      setMessage("Offer updated.");
    } catch (caught) {
      setMessage(caught.message);
    }
  }

  async function deliveryAction(action) {
    try {
      await action(orderId);
      setMessage("Delivery state updated.");
    } catch (caught) {
      setMessage(caught.message);
    }
  }

  return (
    <section className="grid gap-6 lg:grid-cols-2">
      <div className="border border-line bg-panel p-6">
        <h2 className="text-xl font-semibold text-white">Rider offers</h2>
        <button className="mt-4 border border-line px-4 py-3" onClick={ping}>Send location ping</button>
        <ul className="mt-5 space-y-3">{offers.map((offer) => <li key={offer.id} className="border border-line p-3"><p className="text-sm">Order {offer.order_id}</p><div className="mt-3 flex gap-2"><button className="bg-tomato px-3 py-2" onClick={() => offerAction(offer.id, acceptRiderOffer)}>Accept</button><button className="border border-line px-3 py-2" onClick={() => offerAction(offer.id, rejectRiderOffer)}>Reject</button></div></li>)}</ul>
      </div>
      <div className="border border-line bg-panel p-6">
        <h2 className="text-xl font-semibold text-white">Delivery state</h2>
        <label className="mt-5 block text-sm">Order UUID<input className={fieldClass} value={orderId} onChange={(event) => setOrderId(event.target.value)} /></label>
        <div className="mt-5 flex gap-3"><button className="border border-line px-4 py-3" onClick={() => deliveryAction(riderPickedUp)}>Picked up</button><button className="border border-line px-4 py-3" onClick={() => deliveryAction(riderDelivered)}>Delivered</button></div>
        {message ? <p className="mt-4" role="status">{message}</p> : null}
      </div>
    </section>
  );
}

function AdminScreen() {
  const [overview, setOverview] = useState(null);
  const [riders, setRiders] = useState([]);
  const [orders, setOrders] = useState([]);
  const [message, setMessage] = useState("");

  useEffect(() => {
    Promise.all([getAdminOverview(), getAdminRiders(), getAdminOrders()])
      .then(([nextOverview, nextRiders, nextOrders]) => {
        setOverview(nextOverview);
        setRiders(nextRiders);
        setOrders(nextOrders);
      })
      .catch((caught) => setMessage(caught.message));
  }, []);

  return (
    <section>
      {overview ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {Object.entries(overview).map(([key, value]) => <div key={key} className="border border-line bg-panel p-4"><p className="text-sm text-quiet">{key.replaceAll("_", " ")}</p><p className="mt-2 text-2xl text-white">{key === "revenue_paise" ? formatPaise(value) : value}</p></div>)}
        </div>
      ) : null}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="border border-line bg-panel p-6">
          <h2 className="text-xl text-white">Rider locations</h2>
          <Suspense fallback={<p className="mt-4 text-quiet" role="status">Loading rider map…</p>}>
            <div className="mt-4"><CityView riders={riders} /></div>
          </Suspense>
          <ul className="mt-4 space-y-2">{riders.map((rider) => <li key={rider.id}>{rider.name}: {rider.is_online ? `${rider.latitude}, ${rider.longitude}` : "offline"}</li>)}</ul>
        </div>
        <div className="border border-line bg-panel p-6"><h2 className="text-xl text-white">Recent orders</h2><ul className="mt-4 space-y-2">{orders.map((order) => <li key={order.id}>{order.status} / {order.payment_status} / {formatPaise(order.total_paise)}</li>)}</ul></div>
      </div>
      {message ? <p className="mt-4 text-red-300" role="alert">{message}</p> : null}
    </section>
  );
}

function AppRoutes() {
  const navigate = useNavigate();
  const [session, setSession] = useState(() => {
    const token = localStorage.getItem("tomato_access_token");
    const role = localStorage.getItem("tomato_role");
    return token && role ? { role } : null;
  });

  function logout() {
    localStorage.removeItem("tomato_access_token");
    localStorage.removeItem("tomato_role");
    setSession(null);
    navigate("/");
  }

  function setAuth(next) {
    localStorage.setItem("tomato_role", next.role);
    setSession(next);
  }

  return (
    <Routes>
      <Route element={<LandingPage onLogout={logout} session={session} />} path="/" />
      <Route element={session ? <Navigate replace to="/app" /> : <AuthScreen mode="login" onSession={setAuth} />} path="/login" />
      <Route element={session ? <Navigate replace to="/app" /> : <AuthScreen mode="register" onSession={setAuth} />} path="/register" />
      <Route element={<RestaurantDetailPage onLogout={logout} session={session} />} path="/restaurants/:restaurantId" />
      <Route
        element={
          session ? (
            <DashboardPage onLogout={logout} session={session} />
          ) : (
            <Navigate replace state={{ from: "/app" }} to="/login" />
          )
        }
        path="/app"
      />
      <Route element={<Navigate replace to="/" />} path="*" />
    </Routes>
  );
}

function DashboardPage({ session, onLogout }) {
  let screen = null;
  if (session.role === "customer") screen = <CustomerOrderScreen />;
  if (session.role === "restaurant") screen = <><RestaurantManagerScreen /><RestaurantOperations /></>;
  if (session.role === "rider") screen = <RiderScreen />;
  if (session.role === "admin") screen = <AdminScreen />;

  return (
    <div className="dashboard-shell">
      <Nav onLogout={onLogout} session={session} />
      <main className="dashboard-main">{screen}</main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
