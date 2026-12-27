# Architecture

Tomato Live is one backend with four role-based web applications. The API and the background workers are separate processes. They share PostgreSQL and Redis.

```mermaid
flowchart LR
  subgraph clients [Web clients]
    Customer[Customer]
    Restaurant[Restaurant]
    Rider[Rider]
    Admin[Admin]
  end

  clients --> API[FastAPI]
  API --> DB[(PostgreSQL and PostGIS)]
  API --> Redis[(Redis)]
  API --> Outbox[Outbox table]
  Outbox --> Relay[Celery worker]
  Relay --> DB
  Relay --> Redis
  Redis --> Stream[Order event channel]
  Stream --> API
  API --> Customer
```

PostgreSQL stores anything that must survive a crash or be legally consistent: users, orders, payments, offers, and assignments. Redis stores anything that changes many times a minute: rider coordinates, the job queue, and the short-lived messages that drive live tracking.

## Process split

| Process | Responsibility |
| --- | --- |
| `api` | HTTP, authentication, SSE connections |
| `worker` | Dispatch, offer timeouts, payment follow-up, offline sweep |
| `beat` | Starts scheduled jobs such as the worker heartbeat |
| `db` | PostgreSQL 16 with PostGIS |
| `redis` | Location index, broker, and pub/sub |
| `frontend` | One React application with four areas |

A request handler may write an order and an outbox row in the same database transaction. It must not search for a rider or assign one. The worker does that after the transaction commits.

## Data boundaries

Identifiers that are exposed outside the database are UUIDs. Timestamps are timezone-aware and stored in UTC.

Money is an integer count of paise. A price of ₹100.50 is stored as `10050`. Tax is calculated with integer basis points. Five percent is `500` basis points, and half-up rounding uses this formula:

`(amount_paise * basis_points + 5000) // 10000`

The planned food tax is 5 percent. The planned delivery fee is ₹40, stored as `4000` paise. Both values come from configuration so they can change without a code edit.

## Redis databases

One Redis server is divided into three logical databases:

- `0` — rider GEO index, last-seen keys, and pub/sub
- `1` — Celery broker
- `2` — Celery result backend

Clearing the queue does not delete rider positions. A later deployment can move these to separate Redis servers without changing the application code, because each already has its own URL.

## Order and payment states

Order status and payment status are different columns.

Legal order transitions:

`PLACED → ACCEPTED → READY → PICKED_UP → DELIVERED`

Cancellation, decided for phase 3:

- A customer can cancel from `PLACED` or `ACCEPTED`.
- A restaurant can reject a `PLACED` order, and must give a reason.
- Rejection is stored as `CANCELLED` plus an order event that holds the reason. There is no second status for rejection.
- `READY`, `PICKED_UP`, and `DELIVERED` cannot be cancelled by the customer.

A restaurant can accept an order only when its payment status is `SUCCEEDED`. Dispatch starts only after a paid order becomes `READY`.

## Idempotency

`POST /api/orders` requires an `Idempotency-Key` header. The key, the actor, and a hash of the request body are stored in PostgreSQL. The same key and the same body return the original response. The same key with a different body is rejected.

## Location writes

Riders ping about every five seconds. Each ping updates a Redis GEO entry and a last-seen timestamp. That is an in-memory indexed write, and it is the right place for this volume.

A city with 1,000 online riders produces about 12,000 location writes a minute. Redis can absorb that. PostgreSQL should not take a new history row on every ping. The database stores the rider's current location on a slower sample, and it stores assignment facts. A sweeper marks a rider offline when no valid ping has arrived for 60 seconds and removes that rider from the GEO set.

Nearby search uses `GEOSEARCH`. Riders with a stale last-seen value are ignored even if a GEO entry is still present.

## Dispatch and concurrency

When a restaurant marks an order `READY`, the same transaction writes an outbox event. A relay publishes that event to Celery and marks it published. The dispatch task is idempotent on the event id.

The worker:

1. Loads ready, paid orders that still need a rider.
2. Finds nearby online riders in Redis.
3. Drops riders who are offline, stale, or already at capacity.
4. Ranks the rest by distance.
5. Creates a 30-second offer for the nearest eligible rider.
6. On rejection or expiry, offers the next rider.
7. If nobody is eligible, it retries with backoff: 5 seconds, then 10, 20, and so on, capped at 60 seconds, for at most 8 attempts.

Correctness does not depend on a Redis lock.

**One order, one rider.** The accept path opens a database transaction, locks the order row, then locks the rider row. The offer changes from pending to accepted only if it is still pending and `expires_at` is still in the future. A partial unique index allows one active assignment per order. The second transaction waits on the order lock, then finds the order already assigned and stops.

**Late accept.** The expiry check is part of the accept update. The accept fails even when the timeout worker has not run yet. The timeout worker updates only rows that are still pending, so it cannot overwrite an accept that has already committed.

**Capacity.** After the rider row is locked, the transaction counts assignments in `assigned` or `picked_up`. If that count is at the rider's capacity, the transaction rolls back. Two orders cannot take the last slot together, because they both need that rider row lock. The browser's view of capacity is not trusted.

**Crashes and duplicates.** Workers acknowledge a task after it finishes. A crash sends the task again. Conditional updates and unique constraints make the second run a no-op once the first run has committed. Lock order is always the order row, then the rider row. When two rows of the same kind must be locked, the smaller UUID is locked first.

## Payments

The local mock provider can simulate success and failure only in development/test. Staging and production require `PAYMENT_PROVIDER=razorpay`; the legacy `POST /api/payments/webhook` is disabled in those environments.

The customer starts checkout through `POST /api/payments/checkout/{order_id}`. The API creates a Razorpay order for the server-calculated total (integer paise) and returns only the public key ID and provider order information. The browser's callback is sent to `POST /api/payments/razorpay/verify/{order_id}`. The API verifies the checkout HMAC, then fetches the payment from Razorpay and checks its captured status, provider order, currency, and exact amount before recording success.

Razorpay sends `payment.captured` and `payment.failed` events to `POST /api/payments/razorpay/webhook`. The handler verifies `X-Razorpay-Signature` against the exact raw body, checks amount/currency/status/order association, and stores the event ID and payment status in one database transaction. A unique event ID prevents repeat processing. A late failure cannot downgrade a previously successful payment. Browser callbacks are never sufficient by themselves to fulfill an order.

## Live tracking

Customers subscribe to `GET /api/orders/{id}/track` with Server-Sent Events. The API checks the JWT and that the order belongs to that customer.

Workers and API processes publish tracking facts to a Redis channel for that order. Every API process holding a connection receives them. Event ids come from the order event record. The connection sends a heartbeat, and it is removed when the client disconnects.

ETA is distance divided by a documented city speed assumption until a routing engine exists. The interface will say that the time is an estimate. It will not present a false precise arrival time.

## AI support

`POST /api/support/ask` answers only from tools that read the database:

- `get_order_status`
- `get_payment_status`
- `get_rider_location`
- `calculate_order_delay`
- `estimate_delivery_time`
- `classify_delay_reason`

Each tool checks that the caller is allowed to see that order. Missing data returns an explicit unavailable result. The model is not allowed to fill that gap.

Support is deterministic and database-grounded. No generative model is configured; the product does not claim that the current support endpoint is AI-powered.

## Frontend

One Vite application serves all four roles. Routes will separate customer, restaurant, rider, and admin. Server state uses TanStack Query. Local session state uses Zustand. The admin city view uses React Three Fiber with coordinates from the API, and MapLibre is the flat map when WebGL is unavailable or the user prefers it.

The phase 1 screen is only a platform status page. It calls `GET /api/health`.

## Health and configuration

`GET /health` is the container probe. `GET /api/health` is the same check for the browser. The payload reports PostgreSQL, PostGIS, and Redis. A failure returns HTTP 503 and does not include the exception text.

Production startup refuses the development JWT secret, the published webhook test secret, and `ENABLE_EVAL_ACTORS=true`.
