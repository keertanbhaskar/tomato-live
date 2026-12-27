import { useEffect, useMemo, useState } from "react";
import { Check, Clock3, MapPin, Minus, Phone, Plus, ShoppingBag, Star } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import FoodImage from "../FoodImage.jsx";
import { formatPaise } from "../../utils/money.js";
import {
  createAddress,
  createOrder,
  createPaymentCheckout,
  getAddresses,
  getCustomerOrders,
  getMenu,
  getProfile,
  getRestaurants,
  mockPayment,
  reviewOrder,
  sendPhoneOtp,
  updatePhone,
  verifyRazorpayPayment,
  verifyPhoneOtp,
} from "../../services/api.js";

const fieldClass = "mt-2 w-full border border-line bg-ink px-3 py-2 text-white";

function RestaurantRating({ restaurant }) {
  if (restaurant.rating_source === "sample" && restaurant.rating != null) {
    return (
      <span aria-label={`Sample rating: ${restaurant.rating.toFixed(1)} out of 5`} className="inline-flex items-center gap-1 text-sm">
        <Star aria-hidden="true" className="text-amber-400" fill="currentColor" size={15} />
        {restaurant.rating.toFixed(1)} <span className="text-quiet">Sample</span>
      </span>
    );
  }
  if (restaurant.rating == null || restaurant.review_count === 0) {
    return <span className="text-sm text-quiet">No ratings yet</span>;
  }
  return (
    <span aria-label={`${restaurant.rating} out of 5 from ${restaurant.review_count} reviews`} className="inline-flex items-center gap-1 text-sm">
      <Star aria-hidden="true" className="text-amber-400" fill="currentColor" size={15} />
      {restaurant.rating.toFixed(1)} <span className="text-quiet">({restaurant.review_count})</span>
    </span>
  );
}

function ReviewForm({ order, onSubmit }) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await onSubmit(order.id, { rating, comment: comment.trim() || null });
    } finally {
      setBusy(false);
    }
  }

  if (order.status !== "DELIVERED") return null;
  if (order.review) {
    return <p className="mt-3 text-sm text-quiet">Your rating: {order.review.rating}/5</p>;
  }

  return (
    <form className="mt-4 border-t border-line pt-4" onSubmit={submit}>
      <label className="block text-sm" htmlFor={`rating-${order.id}`}>Rate this delivered order</label>
      <select
        className={fieldClass}
        id={`rating-${order.id}`}
        onChange={(event) => setRating(Number(event.target.value))}
        value={rating}
      >
        {[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} {value === 1 ? "star" : "stars"}</option>)}
      </select>
      <label className="mt-3 block text-sm" htmlFor={`review-${order.id}`}>Comment (optional)</label>
      <textarea className={fieldClass} id={`review-${order.id}`} maxLength={500} onChange={(event) => setComment(event.target.value)} rows={2} value={comment} />
      <button className="mt-3 border border-line px-4 py-2" disabled={busy} type="submit">
        {busy ? "Submitting…" : "Submit rating"}
      </button>
    </form>
  );
}

export default function CustomerOrderScreen() {
  const [searchParams] = useSearchParams();
  const [restaurants, setRestaurants] = useState([]);
  const [addresses, setAddresses] = useState([]);
  const [profile, setProfile] = useState(null);
  const [orders, setOrders] = useState([]);
  const [menu, setMenu] = useState([]);
  const [selectedRestaurant, setSelectedRestaurant] = useState("");
  const [selectedAddress, setSelectedAddress] = useState("");
  const [cart, setCart] = useState({});
  const [phoneDraft, setPhoneDraft] = useState("");
  const [editingPhone, setEditingPhone] = useState(true);
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [addressCoordinates, setAddressCoordinates] = useState({ latitude: "", longitude: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [menuLoading, setMenuLoading] = useState(false);

  async function loadOrders() {
    setOrders(await getCustomerOrders());
  }

  useEffect(() => {
    let active = true;
    Promise.all([getRestaurants(), getAddresses(), getProfile(), getCustomerOrders()])
      .then(([nextRestaurants, nextAddresses, nextProfile, nextOrders]) => {
        if (!active) return;
        setRestaurants(nextRestaurants);
        setAddresses(nextAddresses);
        setProfile(nextProfile);
        setPhoneDraft(nextProfile.phone || "");
        setEditingPhone(!nextProfile.phone);
        setOrders(nextOrders);
        setSelectedAddress(nextAddresses[0]?.id || "");
        const requestedRestaurant = searchParams.get("restaurant");
        if (nextRestaurants.some((restaurant) => restaurant.id === requestedRestaurant)) {
          setSelectedRestaurant(requestedRestaurant);
          getMenu(requestedRestaurant)
            .then((items) => { if (active) setMenu(items); })
            .catch((caught) => { if (active) setError(caught.message || "Could not load this menu."); });
        }
      })
      .catch((caught) => {
        if (active) setError(caught.message || "Could not load your ordering details.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [searchParams]);

  const cartItems = useMemo(() => Object.values(cart), [cart]);
  const subtotalPaise = useMemo(
    () => cartItems.reduce((total, line) => total + line.item.price_paise * line.quantity, 0),
    [cartItems],
  );
  const currentRestaurant = restaurants.find((item) => item.id === selectedRestaurant);

  async function chooseRestaurant(id) {
    if (id === selectedRestaurant) return;
    if (cartItems.length > 0 && !window.confirm("Changing restaurant will clear your current cart. Continue?")) return;
    setSelectedRestaurant(id);
    setMenu([]);
    setCart({});
    setError("");
    if (!id) return;
    setMenuLoading(true);
    try {
      setMenu(await getMenu(id));
    } catch (caught) {
      setError(caught.message || "Could not load this menu.");
    } finally {
      setMenuLoading(false);
    }
  }

  function changeQuantity(item, delta) {
    setCart((current) => {
      const next = { ...current };
      const quantity = (next[item.id]?.quantity || 0) + delta;
      if (quantity <= 0) delete next[item.id];
      else next[item.id] = { item, quantity };
      return next;
    });
  }

  async function savePhone(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await updatePhone(phoneDraft);
      setProfile((current) => ({ ...current, phone: result.phone, phone_verified: false }));
      setOtp("");
      setOtpSent(false);
      setEditingPhone(false);
      setMessage("Phone number saved. Verify it once before your first order.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  async function requestOtp() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await sendPhoneOtp();
      setOtpSent(true);
      setMessage(`Verification code sent to ${profile.phone}.`);
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  async function confirmOtp(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await verifyPhoneOtp(otp);
      setProfile((current) => ({ ...current, phone_verified: true }));
      setOtpSent(false);
      setOtp("");
      setMessage("Phone verified. You can place an order.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  async function addAddress(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const payload = {
      label: form.get("label"),
      line1: form.get("line1"),
      line2: form.get("line2") || null,
      city: form.get("city"),
      latitude: Number(form.get("latitude")),
      longitude: Number(form.get("longitude")),
    };
    try {
      const address = await createAddress(payload);
      setAddresses((current) => [...current, address]);
      setSelectedAddress(address.id);
      formElement.reset();
      setAddressCoordinates({ latitude: "", longitude: "" });
      setMessage("Delivery address saved.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  function useCurrentLocation() {
    if (!navigator.geolocation) {
      setError("Location is unavailable in this browser. Enter the address coordinates manually.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setAddressCoordinates({
          latitude: coords.latitude.toFixed(6),
          longitude: coords.longitude.toFixed(6),
        });
        setError("");
      },
      () => setError("Location permission was not granted. Enter the address coordinates manually."),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  }

  async function placeOrder() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const order = await createOrder({
        restaurant_id: selectedRestaurant,
        address_id: selectedAddress,
        items: cartItems.map(({ item, quantity }) => ({ menu_item_id: item.id, quantity })),
      }, crypto.randomUUID());
      setOrders((current) => [order, ...current.filter((entry) => entry.id !== order.id)]);
      setCart({});
      setMessage("Order created. Complete payment to send it to the restaurant.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  async function pay(orderId) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const checkout = await createPaymentCheckout(orderId);
      if (checkout.provider === "mock") {
        await mockPayment(orderId, "success");
        await loadOrders();
        setMessage("Test payment succeeded.");
        return;
      }
      if (
        checkout.provider !== "razorpay" ||
        typeof checkout.key_id !== "string" ||
        typeof checkout.razorpay_order_id !== "string" ||
        typeof checkout.amount_paise !== "number" ||
        typeof checkout.currency !== "string"
      ) {
        throw new Error("Payment service returned an invalid checkout session.");
      }
      if (typeof window.Razorpay !== "function") {
        throw new Error("The payment checkout could not be loaded. Please retry.");
      }

      const paymentResponse = await new Promise((resolve, reject) => {
        const payment = new window.Razorpay({
          key: checkout.key_id,
          amount: checkout.amount_paise,
          currency: checkout.currency,
          name: "Tomato Live",
          description: `Order ${orderId.slice(0, 8)}`,
          order_id: checkout.razorpay_order_id,
          handler: resolve,
          modal: {
            ondismiss: () => reject(new Error("Payment was cancelled. You can retry.")),
          },
        });
        payment.on("payment.failed", (event) => {
          const description = event?.error?.description;
          reject(new Error(typeof description === "string" ? description : "Payment failed. Please retry."));
        });
        payment.open();
      });
      await verifyRazorpayPayment(orderId, paymentResponse);
      await loadOrders();
      setMessage("Payment confirmed.");
    } catch (caught) {
      setError(caught.message || "Payment could not be completed.");
    } finally {
      setBusy(false);
    }
  }

  async function submitReview(orderId, payload) {
    setError("");
    setMessage("");
    try {
      const review = await reviewOrder(orderId, payload);
      setOrders((current) => current.map((order) => (
        order.id === orderId ? { ...order, review } : order
      )));
      setMessage("Thanks for rating your order.");
    } catch (caught) {
      setError(caught.message);
    }
  }

  return (
    <div className="space-y-6">
      {error ? <p className="border border-red-400/40 bg-red-950/30 p-3 text-sm text-red-200" role="alert">{error}</p> : null}
      {message ? <p className="border border-green-400/30 bg-green-950/20 p-3 text-sm text-green-200" role="status">{message}</p> : null}

      <section className="border border-line bg-panel p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm text-quiet">Your account</p>
            <h1 className="mt-1 text-2xl font-semibold text-white">Delivery details</h1>
          </div>
          {profile?.phone_verified ? (
            <span className="inline-flex items-center gap-2 text-sm text-green-300"><Check aria-hidden="true" size={17} /> Phone verified</span>
          ) : null}
        </div>

        <div className="mt-5 grid gap-5 lg:grid-cols-2">
          <section aria-labelledby="phone-heading">
            <h2 className="font-semibold text-white" id="phone-heading"><Phone aria-hidden="true" className="mr-2 inline" size={16} />Contact phone</h2>
            {editingPhone ? (
              <form className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={savePhone}>
                <label className="min-w-0 flex-1 text-sm">
                  Phone number
                  <input autoComplete="tel" className={fieldClass} onChange={(event) => setPhoneDraft(event.target.value)} placeholder="+91 98765 43210" required type="tel" value={phoneDraft} />
                  <span className="mt-1 block text-xs text-quiet">Use a number you can receive SMS on.</span>
                </label>
                <button className="border border-line px-4 py-2.5 text-white" disabled={busy} type="submit">Save phone</button>
              </form>
            ) : (
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <span className="text-white">{profile?.phone}</span>
                {!profile?.phone_verified ? (
                  <button className="bg-tomato px-4 py-2 text-white" disabled={busy} onClick={requestOtp} type="button">
                    {busy ? "Sending…" : "Send verification code"}
                  </button>
                ) : (
                  <button className="border border-line px-3 py-2 text-sm text-white" onClick={() => setEditingPhone(true)} type="button">Change phone</button>
                )}
              </div>
            )}
            {!editingPhone && !profile?.phone_verified && otpSent ? (
              <form className="mt-3 flex flex-wrap items-end gap-3" onSubmit={confirmOtp}>
                <label className="text-sm">
                  SMS verification code
                  <input autoComplete="one-time-code" className={fieldClass} inputMode="numeric" maxLength={8} onChange={(event) => setOtp(event.target.value)} pattern="[0-9]{4,8}" required value={otp} />
                </label>
                <button className="bg-tomato px-4 py-2.5 text-white" disabled={busy} type="submit">{busy ? "Verifying…" : "Verify phone"}</button>
                <button className="border border-line px-3 py-2.5 text-sm text-white" disabled={busy} onClick={requestOtp} type="button">Send a new code</button>
              </form>
            ) : null}
            {profile?.phone_verified ? <p className="mt-2 text-sm text-quiet">Verified once for future orders; changing this number requires re-verification.</p> : null}
          </section>

          <section aria-labelledby="address-heading">
            <h2 className="font-semibold text-white" id="address-heading"><MapPin aria-hidden="true" className="mr-2 inline" size={16} />Delivery address</h2>
            {addresses.length > 0 ? (
              <fieldset className="mt-3 space-y-2">
                <legend className="sr-only">Choose a saved delivery address</legend>
                {addresses.map((address) => (
                  <label className="flex cursor-pointer items-start gap-3 border border-line p-3 text-sm text-white" key={address.id}>
                    <input checked={selectedAddress === address.id} className="mt-1 accent-[#e74735]" name="delivery-address" onChange={() => setSelectedAddress(address.id)} type="radio" />
                    <span><strong>{address.label}</strong><br />{address.line1}{address.line2 ? `, ${address.line2}` : ""}, {address.city}</span>
                  </label>
                ))}
              </fieldset>
            ) : <p className="mt-3 text-sm text-quiet">Add a delivery address to continue.</p>}
          </section>
        </div>

        <details className="mt-5 border-t border-line pt-4">
          <summary className="cursor-pointer text-sm font-medium text-white">Add a delivery address</summary>
          <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={addAddress}>
            <label className="text-sm">Address label<input className={fieldClass} maxLength={80} name="label" placeholder="Home" required /></label>
            <label className="text-sm">City<input className={fieldClass} defaultValue="Bengaluru" maxLength={120} name="city" required /></label>
            <label className="text-sm sm:col-span-2">Address line 1<input autoComplete="address-line1" className={fieldClass} maxLength={255} name="line1" required /></label>
            <label className="text-sm sm:col-span-2">Address line 2 (optional)<input autoComplete="address-line2" className={fieldClass} maxLength={255} name="line2" /></label>
            <div className="sm:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-white">Delivery pin coordinates</p>
                <button className="border border-line px-3 py-2 text-xs text-white" onClick={useCurrentLocation} type="button">Use current location</button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="text-sm">Latitude<input className={fieldClass} max="90" min="-90" name="latitude" onChange={(event) => setAddressCoordinates((current) => ({ ...current, latitude: event.target.value }))} required step="any" type="number" value={addressCoordinates.latitude} /></label>
                <label className="text-sm">Longitude<input className={fieldClass} max="180" min="-180" name="longitude" onChange={(event) => setAddressCoordinates((current) => ({ ...current, longitude: event.target.value }))} required step="any" type="number" value={addressCoordinates.longitude} /></label>
              </div>
              <p className="mt-1 text-xs text-quiet">Choose your delivery location. Coordinates are used for dispatch, not inferred from your street address.</p>
            </div>
            <button className="bg-tomato px-4 py-3 text-white sm:col-span-2 sm:justify-self-start" disabled={busy} type="submit">Save delivery address</button>
          </form>
        </details>
      </section>

      <section className="border border-line bg-panel p-5 sm:p-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-sm text-quiet">Made by local restaurants</p>
            <h2 className="mt-1 text-2xl font-semibold text-white">Choose your food</h2>
          </div>
          <span className="text-sm text-quiet">{restaurants.length} {restaurants.length === 1 ? "restaurant" : "restaurants"}</span>
        </div>
        {loading ? <p className="mt-5 text-quiet" role="status">Loading restaurants…</p> : null}
        {!loading && restaurants.length === 0 ? (
          <div className="mt-5 border border-dashed border-line p-5 text-sm text-quiet">
            No restaurants are listed yet. Restaurant accounts need to publish a menu before customers can order.
          </div>
        ) : null}
        {restaurants.length > 0 ? (
          <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {restaurants.map((restaurant) => (
              <article className={`overflow-hidden border ${selectedRestaurant === restaurant.id ? "border-tomato" : "border-line"}`} key={restaurant.id}>
                <FoodImage alt={`${restaurant.name} restaurant`} className="h-36 w-full object-cover" src={restaurant.image_url} />
                <div className="p-4">
                  <h3 className="font-semibold text-white">{restaurant.name}</h3>
                  <p className="mt-1 text-sm text-quiet">{restaurant.cuisine || "Local restaurant"}</p>
                  {restaurant.delivery_estimate_minutes ? (
                    <p aria-label={`Estimated delivery about ${restaurant.delivery_estimate_minutes} minutes`} className="mt-1 inline-flex items-center gap-1 text-sm text-quiet">
                      <Clock3 aria-hidden="true" size={14} /> ~{restaurant.delivery_estimate_minutes} min
                    </p>
                  ) : null}
                  <div className="mt-2"><RestaurantRating restaurant={restaurant} /></div>
                  <button className="mt-4 w-full border border-line px-3 py-2 text-sm text-white hover:border-tomato" onClick={() => chooseRestaurant(restaurant.id)} type="button">
                    {selectedRestaurant === restaurant.id ? "Selected" : "View menu"}
                  </button>
                </div>
              </article>
            ))}
          </div>
        ) : null}
      </section>

      {currentRestaurant ? (
        <section className="border border-line bg-panel p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm text-quiet">Menu</p>
              <h2 className="mt-1 text-2xl font-semibold text-white">{currentRestaurant.name}</h2>
              <p className="mt-1 text-sm text-quiet">
                {currentRestaurant.cuisine || "Local restaurant"}
                {currentRestaurant.delivery_estimate_minutes ? ` · ~${currentRestaurant.delivery_estimate_minutes} min` : ""}
              </p>
            </div>
            <RestaurantRating restaurant={currentRestaurant} />
          </div>
          {menuLoading ? <p className="mt-5 text-quiet" role="status">Loading menu…</p> : null}
          {!menuLoading && menu.length === 0 ? <p className="mt-5 text-sm text-quiet">This restaurant has not published available menu items yet.</p> : null}
          <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {menu.map((item) => {
              const quantity = cart[item.id]?.quantity || 0;
              return (
                <article className="overflow-hidden border border-line" key={item.id}>
                  <FoodImage alt={item.name} className="h-40 w-full object-cover" src={item.image_url} />
                  <div className="p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        {item.category ? <p className="mb-1 text-xs text-quiet">{item.category}</p> : null}
                        <h3 className="font-semibold text-white">{item.name}</h3>
                        {item.description ? <p className="mt-1 text-sm text-quiet">{item.description}</p> : null}
                      </div>
                      <strong className="whitespace-nowrap text-white">{formatPaise(item.price_paise)}</strong>
                    </div>
                    <div className="mt-4 flex items-center justify-between">
                      {quantity > 0 ? (
                        <div aria-label={`${item.name} quantity`} className="flex items-center gap-3">
                          <button aria-label={`Remove one ${item.name}`} className="border border-line p-2 text-white" onClick={() => changeQuantity(item, -1)} type="button"><Minus size={16} /></button>
                          <span aria-live="polite" className="min-w-5 text-center text-white">{quantity}</span>
                          <button aria-label={`Add one ${item.name}`} className="border border-line p-2 text-white" onClick={() => changeQuantity(item, 1)} type="button"><Plus size={16} /></button>
                        </div>
                      ) : <span className="text-sm text-quiet">Add to your order</span>}
                      {quantity === 0 ? <button className="border border-tomato px-3 py-2 text-sm text-white" onClick={() => changeQuantity(item, 1)} type="button">Add</button> : null}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      ) : null}

      <section className="border border-line bg-panel p-5 sm:p-6">
        <div className="flex items-center gap-2">
          <ShoppingBag aria-hidden="true" className="text-tomato" size={20} />
          <h2 className="text-xl font-semibold text-white">Your order</h2>
        </div>
        {cartItems.length === 0 ? <p className="mt-4 text-sm text-quiet">Choose a restaurant and add menu items to begin.</p> : (
          <>
            <ul className="mt-4 divide-y divide-line">
              {cartItems.map(({ item, quantity }) => (
                <li className="flex flex-wrap items-center justify-between gap-3 py-3" key={item.id}>
                  <span className="text-white">{item.name} × {quantity}</span>
                  <span className="text-white">{formatPaise(item.price_paise * quantity)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-right text-sm text-quiet">Subtotal: <strong className="text-white">{formatPaise(subtotalPaise)}</strong></p>
          </>
        )}
        <button
          className="mt-5 bg-tomato px-5 py-3 font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
          disabled={busy || !profile?.phone_verified || !selectedAddress || cartItems.length === 0}
          onClick={placeOrder}
          type="button"
        >
          {busy ? "Please wait…" : "Place order"}
        </button>
        {!profile?.phone_verified ? <p className="mt-2 text-xs text-quiet">Verify your contact phone once before your first order.</p> : null}
      </section>

      <section aria-labelledby="orders-heading" className="border border-line bg-panel p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold text-white" id="orders-heading">Your orders</h2>
          <button className="border border-line px-3 py-2 text-sm text-white" disabled={busy} onClick={() => loadOrders().catch((caught) => setError(caught.message))} type="button">Refresh order status</button>
        </div>
        {orders.length === 0 ? <p className="mt-4 text-sm text-quiet">Your orders will appear here.</p> : (
          <ul className="mt-4 space-y-4">
            {orders.map((order) => (
              <li className="border border-line p-4" key={order.id}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div><p className="font-medium text-white">Order {order.id.slice(0, 8)}</p><p className="mt-1 text-sm text-quiet">{order.items.map((item) => `${item.name} × ${item.quantity}`).join(", ")}</p></div>
                  <div className="text-right text-sm"><p className="text-white">{order.status.replaceAll("_", " ")}</p><p className="text-quiet">{formatPaise(order.total_paise)}</p></div>
                </div>
                {order.payment_status !== "SUCCEEDED" && order.status !== "CANCELLED" ? (
                  <button className="mt-3 border border-line px-3 py-2 text-sm text-white" disabled={busy} onClick={() => pay(order.id)} type="button">Continue to payment</button>
                ) : null}
                <ReviewForm order={order} onSubmit={submitReview} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
