# Tomato Live

Tomato Live is a food delivery application for Bengaluru. Customers can discover restaurant menus, save delivery addresses, verify a phone number, build a quantity-based cart, place and pay for orders, and follow order status. Local development uses a mock payment provider; the production deployment is configured for Razorpay. Restaurants, riders, and admins have role-specific workspaces backed by the FastAPI service.

The city used for local data and the evaluation hook is Bengaluru. The sample coordinate is `12.9716, 77.5946`.

## Product features

The application has four role-based workspaces on one API:

| Area | What a person can do |
| --- | --- |
| Customer | Register, browse, order, pay with the configured provider, track the rider |
| Restaurant | Manage the menu and move a paid order through preparation |
| Rider | Go online, receive offers, pick up, and deliver within a capacity limit |
| Admin | Watch orders, riders, dispatch, and revenue from database data |

The current application includes its shared infrastructure, role-based authentication, restaurant and menu APIs, customer address management, order and payment workflows, rider dispatch and location handling, live order tracking, and React workspaces. Some production integrations and operational work remain incomplete; see [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Architecture

The API process and the worker process are separate. PostgreSQL is the source of truth. Redis handles rider positions, the job queue, and live messages.

```mermaid
flowchart LR
  clients[Customer Restaurant Rider Admin] --> API[FastAPI]
  API --> DB[(PostgreSQL and PostGIS)]
  API --> Redis[(Redis)]
  API --> Outbox[Outbox table]
  Outbox --> Worker[Celery worker]
  Worker --> DB
  Worker --> Redis
  Redis --> API
```

The full design, including concurrency and payments, is in [docs/architecture.md](docs/architecture.md).

## Technology stack

Backend: Python 3.12, FastAPI, SQLAlchemy 2 async, PostgreSQL, PostGIS, Alembic, Redis, Celery, Pydantic, JWT, Argon2, Pytest, HTTPX, and structured logs.

Frontend: React in JavaScript, Vite, Tailwind CSS, and the rest of the required UI stack declared in `frontend/package.json`. There are no TypeScript files.

## Frontend navigation

- `/` is the public landing page and loads restaurant names and genuine review aggregates from `GET /api/restaurants`.
- `/restaurants/:restaurantId` shows the selected restaurant and its menu from `GET /api/restaurants/{restaurantId}/menu`.
- `/login` and `/register` use the existing authentication API and bearer-token storage.
- `/app` is protected and opens the existing workspace for the signed-in role.
- Customers save delivery addresses with a selected map pin, verify their profile phone with MSG91 OTP before ordering, manage item quantities, pay using the configured provider, and rate delivered orders.
- Restaurants publish menu items and image URLs. Genuine customer reviews determine restaurant ratings when present; development-seed sample ratings are explicitly labeled.

Restaurant and menu photos are public HTTP(S) URLs supplied by the restaurant; the app does not host image uploads. A fresh database has no restaurant records until an owner publishes a profile or the development-only seed is run. Category tiles are informational and do not filter results.

Infrastructure: Docker Compose runs PostgreSQL, Redis, the API, the Celery worker, the Celery beat scheduler, and the frontend.

## Folder structure

```text
backend/app/api            HTTP routes
backend/app/core           settings, logging, errors, money
backend/app/db             engine and Redis client
backend/app/models         database models, from phase 2
backend/app/schemas        request and response models
backend/app/services       business rules
backend/app/repositories   database queries
backend/app/workers        Celery app and tasks
backend/app/integrations   payment and language-model clients
backend/migrations         Alembic migrations
backend/tests              Pytest
frontend/src               React application
simulator                  load simulator, phase 10
docs                       design notes
```

## Database schema

Alembic owns the schema. The initial revision creates user and role profiles, addresses, menus, orders and order items, payments and webhook events, rider offers and assignments, rider locations, order events, idempotency keys, outbox events, and notifications. The current follow-up revision adds customer phone verification, restaurant/menu image URLs, and restaurant reviews.

Money is stored as integer paise. Identifiers exposed to clients are UUIDs. Timestamps are timezone-aware.

PostGIS is enabled by `backend/docker/postgres/01-postgis.sql` the first time the database volume is created.

## Installation

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/). The API container uses Python 3.12 even if the host Python is older.

From this folder:

```powershell
docker compose up --build
```

- API and OpenAPI: http://localhost:8000/docs
- Health: http://localhost:8000/api/health
- Frontend: http://localhost:5173

## Environment setup

`docker-compose.yml` already supplies local development values. Copy `.env.example` to `.env` only when you need to override them. Do not commit `.env`.

Production startup refuses:

- `JWT_SECRET=dev-only-change-me`
- `PAYMENT_WEBHOOK_SECRET=whsec_aiopen_r2_test`
- `ENABLE_EVAL_ACTORS=true`

The published webhook secret is the required local and evaluation value. It is not a production secret.

Phone verification uses MSG91's OTP API. Configure an approved OTP template in MSG91, then set `MSG91_AUTH_KEY` and `MSG91_TEMPLATE_ID` in the local `.env` file. Keep these values private; without them, phone verification returns an explicit unavailable response and customers cannot place orders.

## Docker setup

| Service | Image / build | Port |
| --- | --- | --- |
| `db` | `postgis/postgis:16-3.5` | 5433 on localhost → 5432 in container |
| `redis` | `redis:7-alpine` | 6379 |
| `api` | `backend/Dockerfile` | 8000 |
| `worker` | same image, Celery worker | none |
| `beat` | same image, Celery beat | none |
| `frontend` | `frontend/Dockerfile` development target | 5173 |

Redis uses three databases: `0` for location data, `1` for the queue, and `2` for task results. Redis append-only persistence is on. PostgreSQL and Redis data live in Docker volumes.

The frontend production image is the `production` target of `frontend/Dockerfile`. It serves the built files with nginx and proxies `/api` to the API. Compose currently runs the development target.

## Production deployment (self-managed Docker host)

The default `docker-compose.yml` is **development-only**: it publishes local service ports and uses development credentials. Do not expose it to the public internet. Production uses a separate stack with an internal database/Redis network, a production-only API image, a one-shot migration service, non-root API/worker processes, persistent named volumes, and Caddy-managed HTTPS. It does not publish PostgreSQL, Redis, or the API ports.

Before deploying, provision a supported Docker host with a static public IP, point the domain's DNS `A`/`AAAA` records to it, and allow inbound TCP 80/443 (and UDP 443 for HTTP/3). Set up monitored, encrypted off-host backups for PostgreSQL and test restoration before launch. The production Compose file keeps state on this host; it is not a high-availability design.

1. Copy `.env.production.example` to a private `.env.production` file and set `PUBLIC_DOMAIN`, `ACME_EMAIL`, and the approved `MSG91_TEMPLATE_ID`.
2. Create the directory named by `PRODUCTION_SECRETS_DIR` with host-only access. Create these files **outside the repository**: `db_password`, `redis_password`, `redis_acl`, `database_url`, `database_url_sync`, `redis_url`, `celery_broker_url`, `celery_result_backend`, `jwt_secret`, `payment_webhook_secret`, `razorpay_key_id`, `razorpay_key_secret`, `razorpay_webhook_secret`, and `msg91_auth_key`.
3. Use independent random values for database/Redis passwords, a JWT secret, and both webhook secrets; never reuse the published development webhook key. Store the Razorpay key ID, key secret, and webhook signing secret from the **same Razorpay mode** (test or live). Do not send secrets through chat or commit them.
4. Configure the database URLs to point to `db:5432` with the same database password as `db_password`. Configure the three Redis URLs to point to `redis:6379`, use the `redis_password`, and select databases `0`, `1`, and `2`, respectively. Keep the Redis ACL file synchronized with that password using the format `user default on >YOUR_RANDOM_REDIS_PASSWORD ~* &* +@all`; do not include quotes or a newline in the password itself. URL-encode any special characters in connection URLs.
5. Restrict host access to the `.secrets` directory. Docker's local file-backed secrets must be readable by the intended container processes; validate ownership and permissions on the actual Linux host before launch. The example expects a private host directory and read-only secret mounts.
6. Validate configuration, build, and start from the project root:

   ```sh
   docker compose --env-file .env.production -f docker-compose.prod.yml config --quiet
   docker compose --env-file .env.production -f docker-compose.prod.yml build
   docker compose --env-file .env.production -f docker-compose.prod.yml up -d
   docker compose --env-file .env.production -f docker-compose.prod.yml ps
   ```

   Confirm the `migrate` service exited successfully, API and frontend health checks are healthy, and `https://PUBLIC_DOMAIN/` and `https://PUBLIC_DOMAIN/ready` return successfully. Migrations run as a separate one-shot service; a failed migration blocks API startup.
7. Create the first admin interactively; the password is prompted and is not placed in shell history:

   ```sh
   docker compose --env-file .env.production -f docker-compose.prod.yml exec api \
     python -m app.scripts.create_operator --email admin@example.com --role admin
   ```

   Provision restaurant owners and riders with the same command (`--role restaurant --name "Restaurant name" --latitude ... --longitude ...`, or `--role rider --name "Rider name" --capacity 1`). Restaurant records begin inactive; an administrator must review and activate them before discovery and ordering. Public self-registration is customer-only in staging/production.
8. Configure Razorpay webhooks in the matching mode to send `payment.captured` and `payment.failed` to `https://PUBLIC_DOMAIN/api/payments/razorpay/webhook`; configure its signing secret in `razorpay_webhook_secret`. Run successful and failed test-mode payments first. The legacy `POST /api/payments/webhook` endpoint is not used by the Razorpay production stack; mock payments are disabled there.
9. Configure the MSG91 OTP template and sender settings in the provider account. Test delivery and verification with real approved test numbers. These provider calls cannot be validated until your account credentials/template and Razorpay test credentials are installed.

For updates: back up PostgreSQL, deploy the reviewed image, inspect the migration job and health checks, and keep the previous image available for application rollback. Do not roll back a database migration unless its downgrade and data-loss implications have been explicitly reviewed. Stop with `docker compose ... down` only when intentionally taking the site offline; do not use `down -v` on production data. Follow PostgreSQL and Redis vendor guidance for point-in-time recovery, retention, access control, patching, and alerting. Restrict SSH and the Docker socket to trusted operators.

This repository provides a single-host deployment baseline, not a production operations guarantee. Before accepting real orders, complete provider onboarding and live-mode approval, domain/TLS and DNS checks, data-protection/retention and customer-support policies, restore drills, security review, load/concurrency tests, alerting/incident response, and an independent deployment review. No live-payment, live-SMS, real-domain, backup-restore, or public-host test has been performed from this development workspace.

## Database migrations

From the `backend` directory, inside the API container:

```powershell
docker compose exec api alembic upgrade head
```

Alembic reads `DATABASE_URL_SYNC` from the environment. Compose applies migrations during API startup. For an already-running stack after changing migration files, run the command above. Do not remove the database volume to apply migrations.

## Seed data

Populate a development database with 12 clearly named demo restaurants and 72 menu items (six per restaurant):

```powershell
docker compose exec api python -m app.scripts.seed_demo_data
```

The command is idempotent, preserves existing restaurant IDs and relationships, and only runs when `ENVIRONMENT=development`. Demo records include cuisine, sample delivery estimates, menu categories, prices, availability, photos, and sample ratings; the UI labels sample ratings, and the seed does not create customer reviews. Demo owner accounts are inactive. Replace the demo catalogue with real restaurant-managed data before launch.

## Backend startup

Compose starts the API with reload enabled. A production process should run without reload:

```text
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Worker startup

Compose starts the worker and the scheduler as their own containers. The same commands on a host with the environment variables set are:

```text
celery -A app.workers.celery_app:celery_app worker --loglevel=INFO
celery -A app.workers.celery_app:celery_app beat --loglevel=INFO --schedule=/tmp/celerybeat-schedule
```

The worker acknowledges a task after it finishes. A crash delivers the task again, so tasks have to be safe to run more than once. Celery tasks handle dispatch, offer expiry, offline rider checks, and outbox relay.

## Frontend startup

Compose runs Vite on port 5173 and proxies `/api` to the API container. On the host, from `frontend`:

```powershell
npm install
npm run dev
```

Set `API_PROXY_TARGET` if the API is not on `http://localhost:8000`.

## Vercel frontend deployment

Vercel can host the React frontend, but it does not deploy this application's PostgreSQL/PostGIS, Redis, Celery workers, or FastAPI service from the Vite frontend project. Keep the backend on a separate host running the Docker production stack.

1. In Vercel, set the project's **Root Directory** to `frontend`. The `frontend/vercel.json` rewrite serves the React Router app for client-side routes.
2. Set the Vercel environment variable `VITE_API_BASE_URL` to the public backend origin only, for example `https://api.example.com` (no `/api` suffix and no trailing slash). It is a public URL, not a secret. Redeploy after setting it.
3. On the backend host, set `PUBLIC_DOMAIN` to the backend hostname and set `CORS_ORIGINS` to the exact Vercel site origin, such as `https://your-project.vercel.app`. Multiple allowed origins can be comma-separated. Do not use `*` for production origins.
4. Verify `https://api.example.com/ready` and `https://your-project.vercel.app/`, then test registration, login, restaurant loading, and checkout in provider test mode.

Without a separately reachable backend and the matching CORS origin, Vercel can render the landing page but API-backed features and transactions will not work. The browser-visible `VITE_API_BASE_URL` must never contain credentials.

## API documentation

Interactive docs: http://localhost:8000/docs

Interactive docs are available at `/docs`; the generated contract is at `/openapi.json`.

Important routes include:

- Authentication and profile: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, and customer phone/OTP routes under `/api/auth/me/phone`.
- Discovery and restaurant management: `GET /api/restaurants`, `GET`/`POST /api/restaurants`, `GET`/`PUT /api/restaurants/{restaurant_id}`, and `GET /api/restaurants/{restaurant_id}/menu`. Creation is admin-only; updates require the restaurant owner or an admin.
- Customer addresses: `GET`/`POST /api/addresses` and `PUT`/`DELETE /api/addresses/{address_id}`. Customers can access only their own addresses; addresses used by existing orders cannot be changed or deleted.
- Orders: `POST /api/orders` (requires `Idempotency-Key` and a verified customer phone), `GET /api/orders`, `GET /api/orders/{order_id}`, and `POST /api/orders/{order_id}/status`. Order totals are integer paise and are returned as both `total` and `total_paise`. Dispatch is queued through the outbox/worker rather than run in the order HTTP request.
- Payments: `POST /api/payments/mock/{order_id}` for local test payments; Razorpay deployments use `POST /api/payments/checkout/{order_id}`, `POST /api/payments/razorpay/verify/{order_id}`, and `POST /api/payments/razorpay/webhook`. The legacy `POST /api/payments/webhook` contract is retained for local/evaluation use and is disabled in Razorpay staging/production. Razorpay webhooks use `X-Razorpay-Signature` over the exact raw request body.
- Rider contracts: `POST /api/riders/{rider_id}/location`, `GET /api/riders/{rider_id}/offers`, and `POST /api/riders/{rider_id}/offers/{offer_id}/accept`. Existing `/api/riders/me/...` routes remain available. Location pings can include rider-reported `eta_updates` for active assignments; ETA is omitted unless supplied by the rider.
- Tracking and support: `GET /api/orders/{order_id}/track` (Server-Sent Events) and `POST /api/support/ask`. Tracking is customer-scoped and reports recorded order/rider data. Support answers from the authenticated customer's database records; it is deterministic, not a generative AI service.
- Evaluation: `POST /api/eval/actors` is available only when `ENVIRONMENT=evaluation` and `ENABLE_EVAL_ACTORS=true`.
- Health/readiness: `GET /api/health`, `GET /ready`, and `GET /health` (the last is omitted from OpenAPI).

Protected routes require a bearer access token. Errors use a shared JSON shape, for example `{"error":{"code":"not_found","message":"Not Found"}}`.

## Payments, dispatch, and tracking

PostgreSQL is authoritative for orders, offers, payments, and assignments. Order creation accepts an `Idempotency-Key`. Payment webhook signatures are checked against the raw body and event IDs are replay-protected. Dispatch and expiry run in Celery, with conditional offer updates, database row locks, an active-assignment constraint, and rider-capacity checks. Rider pings use Redis, with offline detection handled by a scheduled task. Order tracking uses SSE and Redis-backed live events.

Local checkout uses a mock payment action. The production stack requires Razorpay and disables mock payments, but live provider credentials and end-to-end payment validation must be configured on the deployment host before launch. Order support is database-grounded and does not invent statuses or ETAs, but it is deterministic rather than generative. No external AI provider is configured, and rider-reported ETAs are only available after a rider submits them.

## Phone verification and restaurant catalogue

Before placing an order, a customer must save a phone number and verify it once with MSG91 OTP. Configure an approved template and set `MSG91_AUTH_KEY` and `MSG91_TEMPLATE_ID` in a private `.env`; do not commit credentials. Live SMS send/verify still needs to be tested with the credentials and template in your MSG91 account.

Restaurants publish menu names, prices in paise, and optional public image URLs from their workspace. Genuine customer ratings are created only after delivered orders and take precedence over any sample rating. Sample ratings are limited to the development seed and are explicitly labeled. A fresh database has no catalogue until a restaurant account publishes data or the development-only demo seed is run.

## Tests

Backend tests:

```powershell
docker compose exec api python -m pytest
```

The backend suite includes route/OpenAPI contract checks and focused coverage for address ownership, exact rider-offer response shape, rider location timestamps, offer expiration/capacity rejection, grounded support privacy, and evaluation actor gating.

Frontend tests and production build:

```powershell
cd frontend
npm test
npm run build
```

The integration-health test is skipped unless explicitly enabled with `RUN_INTEGRATION=1`. A load simulator and live provider integration tests remain outstanding.

## Deployment and remaining work

The default Compose stack is for local development. A separate self-managed production Compose baseline is provided in `docker-compose.prod.yml`; it requires a domain, host-only secret files, live provider configuration, and production-host validation before it can accept real orders. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for current verification results and launch blockers.
# tomato-live
