import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App.jsx";

const restaurants = [
  { id: "restaurant-one", name: "Namma Table", latitude: 12.9716, longitude: 77.5946, image_url: null, cuisine: "South Indian", delivery_estimate_minutes: 25, rating: null, review_count: 0 },
  { id: "restaurant-two", name: "Pasta House", latitude: 12.975, longitude: 77.6, image_url: null, cuisine: "Italian", delivery_estimate_minutes: 35, rating: null, review_count: 0 },
];

const healthReport = {
  status: "ok",
  service: "tomato-live",
  checks: { database: "ok", postgis: "3.5", redis: "ok" },
};

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  };
}

function mockApi({
  restaurantList = restaurants,
  addressList = [],
  loginResult,
  paymentCheckout = { provider: "mock" },
  profile = { name: "Asha", phone: "+919876543210", phone_verified: true, role: "customer" },
} = {}) {
  const fetchMock = vi.fn(async (path, options = {}) => {
    if (path === "/api/health") return jsonResponse(healthReport);
    if (path === "/api/restaurants") return jsonResponse(restaurantList);
    if (path === "/api/auth/me") return jsonResponse(profile);
    if (path === "/api/orders" && (!options.method || options.method === "GET")) return jsonResponse([]);
    if (path === "/api/restaurants/me") return jsonResponse({ id: "restaurant-one", name: "Namma Table", image_url: null });
    if (path === "/api/restaurants/me/menu") {
      if (options.method === "POST") {
        const payload = JSON.parse(options.body);
        return jsonResponse({ id: "dish-created", ...payload }, 201);
      }
      return jsonResponse([]);
    }
    if (path === "/api/restaurants/restaurant-one/menu") {
      return jsonResponse([
        {
          id: "dish-one",
          name: "Masala Dosa",
          description: "Crisp dosa with house-made chutney.",
          image_url: null,
          category: "Breakfast",
          price_paise: 8500,
          is_available: true,
        },
      ]);
    }
    if (path === "/api/addresses" && options.method === "POST") {
      return jsonResponse({ id: "address-created", ...JSON.parse(options.body) }, 201);
    }
    if (path === "/api/addresses") return jsonResponse(addressList);
    if (path === "/api/auth/me/phone" && options.method === "PATCH") {
      return jsonResponse({ phone: "+919876543210", phone_verified: false });
    }
    if (path === "/api/auth/me/phone/otp" && options.method === "POST") return jsonResponse({ message: "Verification code sent" });
    if (path === "/api/auth/me/phone/otp/verify" && options.method === "POST") return jsonResponse({ phone_verified: true });
    if (path === "/api/orders/order-one/review" && options.method === "POST") {
      return jsonResponse({ rating: 5, comment: null });
    }
    if (path === "/api/auth/login" && loginResult) return jsonResponse(loginResult);
    if (path === "/api/auth/register") {
      return jsonResponse({ access_token: "created-token", role: "customer", user_id: "user-one" }, 201);
    }
    if (path === "/api/orders" && options.method === "POST") {
      return jsonResponse({
        id: "order-one",
        status: "PLACED",
        payment_status: "PENDING",
        total_paise: 12925,
        subtotal_paise: 8500,
        tax_paise: 425,
        delivery_fee_paise: 4000,
        items: [{ id: "order-item-one", menu_item_id: "dish-one", name: "Masala Dosa", quantity: 1, unit_price_paise: 8500 }],
        review: null,
      }, 201);
    }
    if (path === "/api/payments/checkout/order-one" && options.method === "POST") {
      return jsonResponse(paymentCheckout);
    }
    if (path === "/api/payments/razorpay/verify/order-one" && options.method === "POST") {
      return jsonResponse({ order_id: "order-one", payment_status: "SUCCEEDED" });
    }
    if (path === "/api/payments/mock/order-one") {
      return jsonResponse({ payment_status: "SUCCEEDED" });
    }
    throw new Error(`Unexpected API request: ${path} ${options.method || "GET"}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  window.history.replaceState({}, "", "/");
  vi.unstubAllGlobals();
});

test("shows a public landing page and loads real restaurant records", async () => {
  const fetchMock = mockApi();
  render(<App />);

  expect(screen.getByRole("heading", { name: /Good Food\..*Great Mood\..*Delivered Live\./ })).toBeInTheDocument();
  expect(screen.getAllByRole("link", { name: "Log in" }).length).toBeGreaterThan(0);
  expect(screen.getAllByRole("link", { name: "Sign up" }).length).toBeGreaterThan(0);
  expect(await screen.findByRole("link", { name: "View Namma Table restaurant and menu" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "View Pasta House restaurant and menu" })).toBeInTheDocument();
  expect(screen.getAllByText("South Indian").length).toBeGreaterThan(0);
  expect(screen.getByText("~25 min")).toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalledWith("/api/addresses", expect.anything());
});

test("filters the loaded restaurant list by restaurant name", async () => {
  mockApi();
  render(<App />);
  await screen.findByRole("link", { name: "View Namma Table restaurant and menu" });

  fireEvent.change(screen.getByRole("searchbox", { name: "Filter restaurants by name" }), {
    target: { value: "pasta" },
  });

  expect(screen.getByRole("link", { name: "View Pasta House restaurant and menu" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "View Namma Table restaurant and menu" })).not.toBeInTheDocument();
});

test("clearly labels sample ratings without presenting them as customer reviews", async () => {
  mockApi({
    restaurantList: [
      {
        id: "demo-restaurant",
        name: "Demo Kitchen",
        latitude: 12.9716,
        longitude: 77.5946,
        image_url: null,
        cuisine: "Cafe",
        delivery_estimate_minutes: 20,
        rating: 4.8,
        review_count: 0,
        rating_source: "sample",
      },
    ],
  });
  render(<App />);

  expect(await screen.findByLabelText("Sample rating: 4.8 out of 5")).toBeInTheDocument();
  expect(screen.getByText("Sample")).toBeInTheDocument();
  expect(screen.getAllByText("Cafe").length).toBeGreaterThan(0);
  expect(screen.getByText("~20 min")).toBeInTheDocument();
  expect(screen.queryByText("(0)")).not.toBeInTheDocument();
});

test("restaurant cards open the API-backed menu detail route", async () => {
  mockApi();
  render(<App />);
  fireEvent.click(await screen.findByRole("link", { name: "View Namma Table restaurant and menu" }));

  expect(await screen.findByRole("heading", { name: "Namma Table" })).toBeInTheDocument();
  expect(await screen.findByText("Masala Dosa")).toBeInTheDocument();
  expect(screen.getByText("Breakfast")).toBeInTheDocument();
  expect(screen.getByText("₹85.00")).toBeInTheDocument();
});

test("login and registration links open the existing auth flow", async () => {
  mockApi();
  render(<App />);
  fireEvent.click(screen.getAllByRole("link", { name: "Log in" })[0]);
  expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("link", { name: "Sign up" }));
  expect(await screen.findByRole("heading", { name: "Create your account" })).toBeInTheDocument();
  expect(screen.getByLabelText("Name")).toBeInTheDocument();
});

test("registration submits through the existing API and enters the protected workspace", async () => {
  const fetchMock = mockApi();
  render(<App />);
  fireEvent.click(screen.getAllByRole("link", { name: "Sign up" })[0]);
  fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Asha" } });
  fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "+919876543210" } });
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "asha@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password1234" } });
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));

  expect(await screen.findByRole("heading", { name: "Delivery details" })).toBeInTheDocument();
  const registration = fetchMock.mock.calls.find(([path]) => path === "/api/auth/register");
  expect(JSON.parse(registration[1].body)).toMatchObject({
    email: "asha@example.com",
    name: "Asha",
    role: "customer",
    phone: "+919876543210",
  });
});

test("successful login preserves access to the protected customer workspace", async () => {
  const fetchMock = mockApi({
    loginResult: { access_token: "customer-token", role: "customer", user_id: "customer-one" },
  });
  render(<App />);
  fireEvent.click(screen.getAllByRole("link", { name: "Log in" })[0]);
  fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "customer@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password123" } });
  fireEvent.click(screen.getByRole("button", { name: "Log in" }));

  expect(await screen.findByRole("heading", { name: "Delivery details" })).toBeInTheDocument();
  expect(localStorage.getItem("tomato_access_token")).toBe("customer-token");
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/auth/login",
    expect.objectContaining({ method: "POST" }),
  );
});

test("customers can build a quantity-based cart, place an order, and test payment", async () => {
  localStorage.setItem("tomato_access_token", "customer-token");
  localStorage.setItem("tomato_role", "customer");
  window.history.pushState({}, "", "/app");
  const fetchMock = mockApi({
    addressList: [
      {
        id: "address-one",
        label: "Home",
        line1: "1 Main Road",
        city: "Bengaluru",
        latitude: 12.97,
        longitude: 77.59,
      },
    ],
  });
  render(<App />);

  await screen.findByText("Choose your food");
  await screen.findByRole("radio", { name: /Home/ });
  fireEvent.click(screen.getAllByRole("button", { name: "View menu" })[0]);
  fireEvent.click(await screen.findByRole("button", { name: "Add" }));
  expect(screen.getByText("Breakfast")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Add one Masala Dosa" }));
  expect(screen.getByText("Masala Dosa × 2")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Place order" }));

  expect(await screen.findByRole("status")).toHaveTextContent("Order created.");
  expect(screen.getByText("PLACED")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Continue to payment" }));
  expect(await screen.findByText("Test payment succeeded.")).toBeInTheDocument();
  expect(fetchMock.mock.calls.some(([path, options]) => path === "/api/orders" && options.method === "POST")).toBe(true);
});

test("customers complete Razorpay checkout and verify the provider response", async () => {
  localStorage.setItem("tomato_access_token", "customer-token");
  localStorage.setItem("tomato_role", "customer");
  window.history.pushState({}, "", "/app");
  const fetchMock = mockApi({
    addressList: [{
      id: "address-one",
      label: "Home",
      line1: "1 Main Road",
      city: "Bengaluru",
      latitude: 12.97,
      longitude: 77.59,
    }],
    paymentCheckout: {
      provider: "razorpay",
      key_id: "rzp_test_public",
      razorpay_order_id: "order_provider_1",
      amount_paise: 12925,
      currency: "INR",
    },
  });
  class FakeRazorpay {
    constructor(options) {
      this.options = options;
    }

    on() {}

    open() {
      this.options.handler({
        razorpay_order_id: "order_provider_1",
        razorpay_payment_id: "pay_provider_1",
        razorpay_signature: "provider-signature",
      });
    }
  }
  vi.stubGlobal("Razorpay", FakeRazorpay);
  render(<App />);

  await screen.findByText("Choose your food");
  fireEvent.click(screen.getAllByRole("button", { name: "View menu" })[0]);
  fireEvent.click(await screen.findByRole("button", { name: "Add" }));
  fireEvent.click(screen.getByRole("button", { name: "Place order" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Order created.");
  fireEvent.click(screen.getByRole("button", { name: "Continue to payment" }));

  expect(await screen.findByText("Payment confirmed.")).toBeInTheDocument();
  const verifyRequest = fetchMock.mock.calls.find(([path]) => path === "/api/payments/razorpay/verify/order-one");
  expect(JSON.parse(verifyRequest[1].body)).toEqual({
    razorpay_order_id: "order_provider_1",
    razorpay_payment_id: "pay_provider_1",
    razorpay_signature: "provider-signature",
  });
});

test("customers must verify their phone and add an address before checkout", async () => {
  localStorage.setItem("tomato_access_token", "customer-token");
  localStorage.setItem("tomato_role", "customer");
  window.history.pushState({}, "", "/app");
  const fetchMock = mockApi({
    profile: { name: "Asha", phone: "+919876543210", phone_verified: false, role: "customer" },
  });
  render(<App />);

  await screen.findByText("Choose your food");
  expect(screen.getByRole("button", { name: "Place order" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Send verification code" }));
  expect(await screen.findByText("Verification code sent to +919876543210.")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("SMS verification code"), { target: { value: "123456" } });
  fireEvent.click(screen.getByRole("button", { name: "Verify phone" }));
  expect(await screen.findByText("Phone verified. You can place an order.")).toBeInTheDocument();

  fireEvent.click(screen.getByText("Add a delivery address"));
  fireEvent.change(screen.getByLabelText("Address label"), { target: { value: "Home" } });
  fireEvent.change(screen.getByLabelText("Address line 1"), { target: { value: "1 Main Road" } });
  fireEvent.change(screen.getByLabelText("Latitude"), { target: { value: "12.97" } });
  fireEvent.change(screen.getByLabelText("Longitude"), { target: { value: "77.59" } });
  fireEvent.click(screen.getByRole("button", { name: "Save delivery address" }));
  expect(await screen.findByText("Delivery address saved.")).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: /Home/ })).toBeChecked();

  fireEvent.click(screen.getAllByRole("button", { name: "View menu" })[0]);
  fireEvent.click(await screen.findByRole("button", { name: "Add" }));
  expect(screen.getByRole("button", { name: "Place order" })).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "Place order" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Order created.");

  const verification = fetchMock.mock.calls.find(([path]) => path === "/api/auth/me/phone/otp/verify");
  expect(JSON.parse(verification[1].body)).toEqual({ otp: "123456" });
});

test("unauthenticated visitors are redirected away from the protected workspace", async () => {
  window.history.pushState({}, "", "/app");
  mockApi();
  render(<App />);

  expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
});

test("restaurant loading failures show a retryable, accessible error state", async () => {
  const fetchMock = vi.fn(async (path) => {
    if (path === "/api/health") return jsonResponse(healthReport);
    return jsonResponse({ error: { message: "A required service is unavailable" } }, 503);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  expect(await screen.findByRole("alert")).toHaveTextContent("A required service is unavailable");
  expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
});

test("an empty API restaurant list shows an honest empty state", async () => {
  mockApi({ restaurantList: [] });
  render(<App />);

  expect(await screen.findByRole("heading", { name: "Good things are coming" })).toBeInTheDocument();
});

test("keeps the live platform health checks available from the landing page", async () => {
  mockApi();
  render(<App />);

  expect(await screen.findByText("3.5")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Check again" })).toBeEnabled();
});
