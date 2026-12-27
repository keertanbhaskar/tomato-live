# Tomato Live Project Status

Audit date: 2026-12-27

## Overall status

Tomato Live has a production deployment baseline, but it is **not launch-ready or production-verified**. The React frontend now has Vercel SPA routing and configurable API-origin support. Vercel hosts only the frontend; the FastAPI/PostGIS/Redis/Celery backend still requires a separately reachable host. Provider verification and operational readiness checks remain outstanding.

## Implemented

- FastAPI backend and React/Vite frontend with PostgreSQL/PostGIS, Redis, Celery worker, and Celery beat.
- Alembic-managed schema through `0006_razorpay_payment_order`.
- Role-based authentication, JWT access tokens, Argon2 password hashing, protected routes, and customer-only public registration in staging/production.
- Restaurant/menu discovery and management, idempotent demo seed for 12 restaurants and 72 menu items, customer addresses, phone verification, quantity-based cart, checkout, and order history.
- Development/test mock payments and server-created Razorpay checkout with server-side signature/provider verification and signed, idempotent webhook handling.
- Order state transitions, asynchronous Celery dispatch, rider location/offline handling, offer expiry, capacity enforcement, and database concurrency protections.
- Customer-scoped SSE tracking and deterministic, database-grounded support responses.
- Evaluation actor generation disabled outside evaluation environments.
- Production settings validation, secret-file inputs, Redis-backed authentication rate limits, trusted-host checks, and disabled production API docs.
- Separate production Docker Compose stack with a migration job, internal database/Redis network, health checks, non-root application containers, and Caddy TLS reverse proxy.
- Vercel SPA rewrite and `VITE_API_BASE_URL` support for a separately hosted API; production Compose allows an explicit Vercel CORS origin.
- Operator-account provisioning command and updated deployment documentation.

## Verification performed

Latest local checks:

- Development Docker services are running; `/ready` returns HTTP 200 and reports PostgreSQL, PostGIS 3.5, and Redis healthy.
- Frontend `/` returns HTTP 200.
- Development database migration is `0006_razorpay_payment_order` (head).
- Backend tests: **61 passed, 1 skipped**. The skipped integration-health test requires `RUN_INTEGRATION=1`. Test runs emit short-HMAC-key warnings from development test configuration.
- Frontend tests: **16 passed**, including configured cross-origin API URL behavior.
- Frontend production build succeeds. `CityView` is replaced by a small production placeholder chunk; no oversized 3D chunk warning remains.
- Browser smoke check confirmed the landing page renders and Login/Sign Up navigate to `/login` and `/register`. This did not submit an order or payment.
- Vercel configuration parses as JSON, Vite build succeeds with `VITE_API_BASE_URL`, and production Compose resolves an explicit Vercel CORS origin.
- `npm audit` reports **0 known vulnerabilities** for the frontend dependency lockfile.
- Backend development image rebuilt on Debian Trixie; the backend suite still reports **61 passed, 1 skipped**. The production API image also builds on Trixie.
- Production API image now upgrades Debian packages and pins pip/certifi/msgpack/setuptools/urllib3 to versions reported as fixed by the prior scan.

Previously verified during production setup:

- Backend and frontend production Docker images built successfully.
- Production Compose configuration validated with a temporary non-secret MSG91 template value.
- Production migration `0006` has **not** been run against a production database.

Security scan follow-up:

- The pre-Trixie API image's detailed Trivy scan reported 90 Debian OS findings (88 high, 2 critical) and 8 Python findings (7 high, 1 critical). After upgrading pip and the listed Python packages, `pip-audit` reported no known vulnerabilities on that pre-Trixie image.
- The current Trixie production image has **not** yet had a detailed Trivy/pip-audit rescan. Do not treat the older scan as evidence about the current image; re-scan and triage findings before launch. The OSV image scanner also returned aggregate counts without usable per-finding details.

## Blockers before accepting real orders

- No production backend host or API domain has been provisioned or tested. The Vercel project needs Root Directory `frontend` and `VITE_API_BASE_URL`; API-backed features still require a separately deployed backend.
- Create private, strong secrets on that host and validate file ownership/readability for the container users. Never put secrets in chat or tracked files.
- Complete Razorpay onboarding; configure matching-mode API and webhook credentials; test success, failure, replay, and refund/exception flows in provider test mode before live mode.
- Configure the approved MSG91 template and credentials; verify SMS delivery and OTP verification with approved test numbers.
- Seed and review real restaurant-managed catalogue content and licensed image URLs. Demo records are for development only.
- Run production database migrations and verify startup/readiness using the real secret files. Confirm the production Redis ACL and secret mounts work on Linux.
- Establish encrypted off-host backups and complete a restore drill. Configure monitoring, alerting, incident response, data retention, customer support, and rollback procedures.
- Re-scan and triage the current Trixie production image, pin or lock backend dependencies, and complete dependency/image scans.
- Add/run browser E2E and deeper integration/concurrency tests for checkout, dispatch, SSE reconnects, and webhook idempotency; run the load simulator.
- No live payment, live SMS, browser E2E, load test, public-host/TLS, or backup-restore test has been completed.

## Run and validate locally

```powershell
docker compose up --build
docker compose exec api alembic upgrade head
docker compose exec api python -m pytest
Set-Location frontend
npm test
npm run build
```

For production deployment steps and required secret files, see the production deployment section in `README.md`. Do not expose the development Compose stack to the public internet. PostgreSQL remains authoritative for orders, payments, offers, and assignments; Redis is used for location, queues, and live event distribution. Money is stored as integer paise. `ENABLE_EVAL_ACTORS` must remain false outside evaluation environments.
