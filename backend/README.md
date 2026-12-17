# ShopSphere backend — Phase 1

This backend verifies Supabase access tokens, creates customer orders, exposes
owner-scoped order history, and provides role-checked admin order operations. It
does not run migrations or process real payments.

## Database structures already present

The repository migrations describe these commerce tables:

- `shopsphere_auth_identities`, an app-owned UUID anchor for verified Supabase users.
- `shopsphere_roles` and `shopsphere_profiles`, linked to that identity table.
- `shopsphere_categories`, with a one-to-many relationship to `shopsphere_products`.
- `shopsphere_orders`, linked to that identity table.
- `shopsphere_order_items`, linked to an order and optionally a product.

The backend uses `DATABASE_URL` only on the server. Commerce routes need a
trusted backend database role with the required table grants and RLS bypass (or
table ownership); keep that credential server-side because it can access customer
and order data. In production, set `sslmode=verify-full` (or an approved
certificate-verifying mode) in `DATABASE_URL`; production startup rejects missing
database/Auth settings and unencrypted database URLs. Supabase Auth validates
each bearer token at `/auth/v1/user`; the backend uses only the UUID from that
verified response. Profile writes and checkout insert that UUID into
`shopsphere_auth_identities` with `ON CONFLICT DO NOTHING` in the same PostgreSQL
transaction as the commerce write. The mirror stores no token, password, email,
or role information. Admin access remains a separate, operator-assigned
`shopsphere_roles` record checked in the same transaction as each admin
operation. Customers have no role assignment endpoint.

## Local setup

Use Python 3.11 or newer.

### 1. Create a Python virtual environment

From the project root directory:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
```

### 2. Install backend dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example environment file:

```bash
cp .env.example .env
```

Configure the following values in `backend/.env`:

- `DATABASE_URL`: PostgreSQL connection URL. The current self-hosted deployment uses local PostgreSQL.
- `SUPABASE_URL`: Supabase project URL used for authentication.
- `SUPABASE_ANON_KEY`: Public Supabase anon key used for access-token verification.
- `FRONTEND_ORIGIN`: Exact browser origin allowed by FastAPI CORS middleware.
- `ORDER_RESERVATION_SECONDS`: Duration of unpaid checkout stock reservations.

The backend automatically loads `backend/.env` using `python-dotenv`. Existing process environment variables take priority over values in the `.env` file.

Never commit `backend/.env`, database credentials, or service-role keys.

### 4. Start the FastAPI backend

From the `backend/` directory:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

FastAPI listens on `127.0.0.1:8000`.

### 5. Frontend and Nginx deployment

During frontend development, Vite normally runs at:

```text
http://localhost:5173
```

In the self-hosted Ubuntu deployment:

- Nginx serves the production frontend.
- Nginx listens on HTTP port 80.
- Nginx forwards API requests to FastAPI at `127.0.0.1:8000`.
- FastAPI communicates with local PostgreSQL.

Access the deployed website at:

```text
http://127.0.0.1
```

Port 80 is the default HTTP port, so it does not need to be specified in the URL.

The frontend and API use the same browser origin through Nginx. Therefore, browser-to-API requests in this deployment do not require cross-origin access.

Supabase Auth remains an external authentication service. PostgreSQL stores the ShopSphere commerce data in the local deployment.

## Applying migrations

Existing migration files are immutable and must be applied in timestamp order. Do not modify previously applied migrations.

### Local Supabase development

For a local Supabase stack, start the services and apply pending migrations without resetting the database:

```bash
supabase start
supabase migration up --local
```

### Standalone PostgreSQL and AWS RDS

For standalone PostgreSQL or AWS RDS without Supabase-managed Auth, run:

```bash
psql -d your_database -f backend/sql/postgres_auth_compat_bootstrap.sql
```

Run the compatibility bootstrap once before applying the migration sequence.

It creates the historical `auth.users(id)`, `auth.uid()`, and database roles required by existing migrations.

Then apply pending migrations using the Supabase CLI database URL mode.

The identity migration backfills UUIDs, moves commerce foreign keys to the app-owned identity table, and retains compatibility objects needed by existing RLS expressions.

**Important:** Never run the compatibility bootstrap against Supabase-managed Auth.

Take a database backup before applying migrations to an important environment. Never reset a database containing application data just to apply migrations.

## Health endpoints

- `GET /health/live`: API process liveness, independent of PostgreSQL.
- `GET /health/database`: executes `SELECT 1`; returns HTTP 503 unless the URL is
  configured and the query succeeds.
- `GET /health/ready`: returns ready only when the database configuration is valid and PostgreSQL is reachable.
- `GET /api/products`: public, read-only catalog with search, category slug,
  sort, limit, and offset query parameters. Production CORS permits only the
  exact `FRONTEND_ORIGIN`; set that to the deployed frontend origin.
- `POST /orders`: validates an authenticated order request, loads and locks product
  rows, checks stock, calculates totals from database prices, decrements inventory,
  and stores order item snapshots and expiring inventory reservations in one transaction.
  Send a UUID `Idempotency-Key` header; the same key and request replay the same order.
  Payment remains pending. Run `python -m app.expire_reservations` periodically to
  cancel expired unpaid orders and release their stock; the worker is safe to retry.
- `GET /orders` and `GET /orders/{id}`: return only the authenticated user's orders.
- `GET /admin/orders` and `PATCH /admin/orders/{id}/status`: require a verified
  Supabase user whose database role is `admin`; status changes follow allowed
  lifecycle transitions.

When `DATABASE_URL` is absent, `/health/live` can still return HTTP 200.
`/health/database` and `/health/ready` return HTTP 503 with the database state
reported as `not_configured`. A successful database connection is never assumed.

## Tests

Run the backend test suite from the project root:

```bash
python -m pytest backend/tests -q
```

The test suite includes unit tests and PostgreSQL integration tests.

### PostgreSQL integration tests

Integration tests require an already migrated, disposable local PostgreSQL database whose name ends in `_test`.

Set `TEST_DATABASE_URL` to a local database only. Supported hosts are `localhost`, `127.0.0.1`, and `::1`. Remote database URLs are rejected.

The integration tests cover:

- Database transaction rollback.
- Concurrent checkout and idempotency.
- Customer identity synchronization.
- Stock and overselling prevention.
- Reservation expiry.
- Database role checks.
- Order status transitions.

Never use a production database, Supabase remote database, or AWS RDS database for these tests.

### Verified test result

The complete backend test suite passed:

```text
76 passed
```

## Migration and recovery

### Checkout reservations and idempotency migration

The migration `20261204130000_checkout_reservations_and_idempotency.sql` adds:

- A nullable `reservation_expires_at` column to `shopsphere_orders`.
- An index for pending orders with reservation expiry.
- The `shopsphere_inventory_reservations` table to track reserved, released, and fulfilled stock.
- The `shopsphere_checkout_requests` table to prevent duplicate checkout requests.
- A composite primary key using `(user_id, idempotency_key)`.
- A unique constraint on `(order_id, product_id)` in the reservations table.
- Row Level Security (RLS) on both internal tables.
- Revocation of direct browser-role privileges on both tables.

Existing orders do not receive synthetic reservations. New checkout operations use a database transaction to record the order, idempotency claim, item snapshots, and stock deductions.

### Recovery and rollback

Before applying migrations:

1. Take a database backup.
2. Confirm the backend release supports the new schema.
3. Apply the migration through the approved database workflow.

For recovery:

1. Stop checkout traffic and expiry workers.
2. Reconcile reserved quantities against order and reservation history.
3. Restore a compatible backend release or prefer a corrective migration.

Do not drop reservation or idempotency tables while their records are still needed.

A full schema rollback requires a separately reviewed migration. It must account for both internal tables, their indexes, and `shopsphere_orders.reservation_expires_at` in dependency order. Dropping these objects discards reservation and idempotency history.

Keep the Phase 1 checkout security migration and its RLS restrictions in place. Never restore direct browser order-write privileges. Admin role assignment must remain an operator-controlled database action.
