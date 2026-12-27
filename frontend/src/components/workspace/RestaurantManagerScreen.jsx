import { useEffect, useState } from "react";
import { ImagePlus } from "lucide-react";
import FoodImage from "../FoodImage.jsx";
import { addMenuItem, getMyMenu, getMyRestaurant, updateMyRestaurant } from "../../services/api.js";
import { formatPaise } from "../../utils/money.js";

const fieldClass = "mt-2 w-full border border-line bg-ink px-3 py-2 text-white";

function toPaise(rupees) {
  const match = /^(0|[1-9]\d*)(?:\.(\d{1,2}))?$/.exec(rupees.trim());
  if (!match) throw new Error("Enter a price with up to two decimal places.");
  const paise = BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0"));
  if (paise > BigInt(Number.MAX_SAFE_INTEGER)) throw new Error("Price is too large.");
  return Number(paise);
}

export default function RestaurantManagerScreen() {
  const [restaurant, setRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);
  const [imageUrl, setImageUrl] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [deliveryEstimate, setDeliveryEstimate] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    Promise.all([getMyRestaurant(), getMyMenu()])
      .then(([nextRestaurant, nextMenu]) => {
        setRestaurant(nextRestaurant);
        setImageUrl(nextRestaurant.image_url || "");
        setCuisine(nextRestaurant.cuisine || "");
        setDeliveryEstimate(nextRestaurant.delivery_estimate_minutes?.toString() || "");
        setMenu(nextMenu);
      })
      .catch((caught) => setError(caught.message || "Could not load restaurant details."))
      .finally(() => setLoading(false));
  }, []);

  async function saveRestaurantProfile(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const profile = {
        image_url: imageUrl.trim() || null,
        cuisine: cuisine.trim() || null,
        delivery_estimate_minutes: deliveryEstimate ? Number(deliveryEstimate) : null,
      };
      await updateMyRestaurant(profile);
      setRestaurant((current) => ({ ...current, ...profile }));
      setMessage("Restaurant details saved.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitMenuItem(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      const created = await addMenuItem({
        name: form.get("name"),
        description: form.get("description") || null,
        image_url: form.get("image_url") || null,
        category: form.get("category"),
        price_paise: toPaise(String(form.get("price_rupees"))),
        is_available: form.get("is_available") === "on",
      });
      setMenu((current) => [...current, created]);
      formElement.reset();
      setMessage("Menu item published.");
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <p className="text-quiet" role="status">Loading restaurant workspace…</p>;

  return (
    <div className="space-y-6">
      {error ? <p className="border border-red-400/40 bg-red-950/30 p-3 text-sm text-red-200" role="alert">{error}</p> : null}
      {message ? <p className="border border-green-400/30 bg-green-950/20 p-3 text-sm text-green-200" role="status">{message}</p> : null}
      <section className="border border-line bg-panel p-5 sm:p-6">
        <p className="text-sm text-quiet">Restaurant workspace</p>
        <h1 className="mt-1 text-2xl font-semibold text-white">{restaurant?.name || "Your restaurant"}</h1>
        <form className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_180px_160px] lg:items-end" onSubmit={saveRestaurantProfile}>
          <label className="text-sm text-white">
            Restaurant photo URL
            <input className={fieldClass} onChange={(event) => setImageUrl(event.target.value)} placeholder="https://example.com/restaurant.jpg" type="url" value={imageUrl} />
          </label>
          <label className="text-sm text-white">
            Cuisine
            <input className={fieldClass} maxLength={80} onChange={(event) => setCuisine(event.target.value)} placeholder="South Indian" value={cuisine} />
          </label>
          <label className="text-sm text-white">
            Delivery estimate (minutes)
            <input className={fieldClass} max="240" min="1" onChange={(event) => setDeliveryEstimate(event.target.value)} placeholder="30" type="number" value={deliveryEstimate} />
          </label>
          <button className="border border-line px-4 py-3 text-white" disabled={busy} type="submit">Save details</button>
        </form>
        <p className="mt-2 text-xs text-quiet">Use an image you own or are licensed to display. Customers see an illustration if no photo is set.</p>
        <FoodImage alt={restaurant?.name || "Restaurant"} className="mt-4 h-48 w-full max-w-xl object-cover" src={restaurant?.image_url} />
      </section>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <form className="border border-line bg-panel p-5 sm:p-6" onSubmit={submitMenuItem}>
          <div className="flex items-center gap-2"><ImagePlus aria-hidden="true" className="text-tomato" size={19} /><h2 className="text-xl font-semibold text-white">Add a menu item</h2></div>
          <label className="mt-4 block text-sm text-white">Dish name<input autoComplete="off" className={fieldClass} maxLength={160} name="name" required /></label>
          <label className="mt-3 block text-sm text-white">Description (optional)<textarea className={fieldClass} maxLength={1000} name="description" rows={3} /></label>
          <label className="mt-3 block text-sm text-white">Category<input className={fieldClass} defaultValue="Main course" maxLength={80} name="category" required /></label>
          <label className="mt-3 block text-sm text-white">Food photo URL<input className={fieldClass} name="image_url" placeholder="https://example.com/dish.jpg" type="url" /></label>
          <label className="mt-3 block text-sm text-white">Price (₹)<input className={fieldClass} inputMode="decimal" min="0" name="price_rupees" pattern="(0|[1-9][0-9]*)(\.[0-9]{1,2})?" required step="0.01" type="number" /></label>
          <label className="mt-4 flex items-center gap-2 text-sm text-white"><input defaultChecked className="accent-[#e74735]" name="is_available" type="checkbox" /> Available to customers</label>
          <button className="mt-5 bg-tomato px-4 py-3 text-white" disabled={busy} type="submit">{busy ? "Saving…" : "Publish menu item"}</button>
        </form>

        <section className="border border-line bg-panel p-5 sm:p-6">
          <h2 className="text-xl font-semibold text-white">Published menu</h2>
          {menu.length === 0 ? <p className="mt-4 text-sm text-quiet">No menu items yet. Add the dishes you currently serve.</p> : (
            <ul className="mt-4 divide-y divide-line">
              {menu.map((item) => (
                <li className="flex items-center gap-4 py-4" key={item.id}>
                  <FoodImage alt={item.name} className="h-20 w-24 shrink-0 object-cover" src={item.image_url} />
                  <div className="min-w-0 flex-1">
                    <h3 className="font-medium text-white">{item.name}</h3>
                    <p className="mt-1 text-xs text-tomato">{item.category || "Other"} · {item.is_available ? "Available" : "Unavailable"}</p>
                    {item.description ? <p className="mt-1 text-sm text-quiet">{item.description}</p> : null}
                  </div>
                  <strong className="whitespace-nowrap text-white">{formatPaise(item.price_paise)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      </section>
    </div>
  );
}
