const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

function apiUrl(path) {
  return `${API_BASE_URL}${path}`;
}

export async function getHealth() {
  const response = await fetch(apiUrl("/api/health"));
  const body = await response.json();
  if (!body || !body.checks) {
    throw new Error("Health check returned an unexpected response");
  }
  return body;
}

function authHeaders(extra = {}) {
  const token = localStorage.getItem("tomato_access_token");
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

export async function apiRequest(path, options = {}) {
  const headers = authHeaders(options.headers);
  const response = await fetch(apiUrl(path), { ...options, headers });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const message = body?.error?.message || body?.detail || "Request failed";
    throw new Error(message);
  }
  return body;
}

export function login(payload) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function register(payload) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getProfile() {
  return apiRequest("/api/auth/me");
}

export function updatePhone(phone) {
  return apiRequest("/api/auth/me/phone", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone }),
  });
}

export function sendPhoneOtp() {
  return apiRequest("/api/auth/me/phone/otp", { method: "POST" });
}

export function verifyPhoneOtp(otp) {
  return apiRequest("/api/auth/me/phone/otp/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ otp }),
  });
}

export async function getRestaurants(options = {}) {
  const restaurants = await apiRequest("/api/restaurants", options);
  if (
    !Array.isArray(restaurants) ||
    restaurants.some(
      (restaurant) =>
        !restaurant ||
        typeof restaurant.id !== "string" ||
        typeof restaurant.name !== "string",
    )
  ) {
    throw new Error("The restaurant service returned an unexpected response");
  }
  return restaurants;
}

export function getMenu(restaurantId, options = {}) {
  return apiRequest(`/api/restaurants/${restaurantId}/menu`, options);
}

export function getMyRestaurant() {
  return apiRequest("/api/restaurants/me");
}

export function updateMyRestaurant(payload) {
  return apiRequest("/api/restaurants/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getMyMenu() {
  return apiRequest("/api/restaurants/me/menu");
}

export function addMenuItem(payload) {
  return apiRequest("/api/restaurants/me/menu", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getAddresses() {
  return apiRequest("/api/addresses");
}

export function createAddress(payload) {
  return apiRequest("/api/addresses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getCustomerOrders() {
  return apiRequest("/api/orders");
}

export function createOrder(payload, idempotencyKey) {
  return apiRequest("/api/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify(payload),
  });
}

export function reviewOrder(orderId, payload) {
  return apiRequest(`/api/orders/${orderId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function createPaymentCheckout(orderId) {
  return apiRequest(`/api/payments/checkout/${orderId}`, { method: "POST" });
}

export function verifyRazorpayPayment(orderId, payload) {
  return apiRequest(`/api/payments/razorpay/verify/${orderId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function mockPayment(orderId, outcome = "success") {
  return apiRequest(`/api/payments/mock/${orderId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ outcome }),
  });
}

export function getOrder(orderId) {
  return apiRequest(`/api/orders/${orderId}`);
}

export function restaurantReady(orderId) {
  return apiRequest(`/api/orders/${orderId}/ready`, { method: "POST" });
}

export function restaurantAccept(orderId) {
  return apiRequest(`/api/orders/${orderId}/accept`, { method: "POST" });
}

export function riderLocation(payload) {
  return apiRequest("/api/riders/me/location", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getRiderOffers() {
  return apiRequest("/api/riders/me/offers");
}

export function acceptRiderOffer(offerId) {
  return apiRequest(`/api/riders/me/offers/${offerId}/accept`, { method: "POST" });
}

export function rejectRiderOffer(offerId) {
  return apiRequest(`/api/riders/me/offers/${offerId}/reject`, { method: "POST" });
}

export function riderPickedUp(orderId) {
  return apiRequest(`/api/orders/${orderId}/picked-up`, { method: "POST" });
}

export function riderDelivered(orderId) {
  return apiRequest(`/api/orders/${orderId}/delivered`, { method: "POST" });
}

export function getAdminOverview() {
  return apiRequest("/api/admin/overview");
}

export function getAdminRiders() {
  return apiRequest("/api/admin/riders");
}

export function getAdminOrders() {
  return apiRequest("/api/admin/orders");
}

export function askSupport(payload) {
  return apiRequest("/api/support/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
