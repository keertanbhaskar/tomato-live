# Tomato Live agent guide

This file is the working agreement for anyone changing the repository.

## Current phase

Phase 1, foundation, is in place. Do not start a later phase until the current phase has been run and its failures fixed.

The phases are:

1. Foundation: structure, configuration, Docker, health checks.
2. Database and authentication.
3. Orders, idempotency, and payments.
4. Rider location and offline detection.
5. Asynchronous dispatch and concurrency tests.
6. Live tracking, ETA, and grounded AI support.
7. Frontend design system.
8. Customer, restaurant, rider, and admin screens.
9. Connect every screen to the real API.
10. Tests and the load simulator.
11. Deployment documentation and the finished README.

## Rules that do not change

- JavaScript only on the frontend. No `.ts` or `.tsx` files.
- PostgreSQL is the authority for orders, payments, offers, and assignments.
- Redis is for location, cache, queues, and live event distribution.
- Dispatch work runs in Celery, not inside an HTTP handler.
- Money is an integer number of paise. Never use `float` for money.
- Do not invent dashboard numbers, rider movement, or AI answers.
- Do not log secrets, raw webhook bodies, or database exception text.
- Keep the required routes and JSON fields in section 13 of the project brief unchanged.
- `ENABLE_EVAL_ACTORS` stays false unless the process is an evaluation environment.
- Do not commit `.env`.

## Concurrency rules for the dispatch phase

- Lock the order row before the rider row.
- Accept an offer with one conditional update: still pending, and `expires_at` is in the future.
- Enforce a partial unique index so an order has one active assignment.
- Lock the rider row, then count active assignments, before taking capacity.
- Redis locks are never the proof that an assignment is valid.
- Tasks must be safe to run twice because workers acknowledge a task only after it finishes.
