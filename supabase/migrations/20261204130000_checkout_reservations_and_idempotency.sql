/*
  ShopSphere Phase 1.1: bounded stock holds and checkout idempotency.

  Additive and safe for existing orders: reservation_expires_at is nullable, and
  pre-existing orders receive no synthetic reservations. New checkout writes,
  idempotency claims, item snapshots, and stock deductions are one transaction.
  Browser roles receive no privileges on either internal table.

  Recovery: stop checkout traffic, run the trusted expiration worker to release
  active holds, reconcile stock against order/reservation history, and restore a
  compatible backend. Keep the Phase 1 security migration in place; do not restore
  authenticated INSERT grants. See backend/README.md before any schema rollback.
*/

ALTER TABLE public.shopsphere_orders
  ADD COLUMN IF NOT EXISTS reservation_expires_at timestamptz;

CREATE INDEX IF NOT EXISTS shopsphere_orders_pending_reservation_expiry_idx
  ON public.shopsphere_orders (reservation_expires_at, id)
  WHERE status = 'pending' AND simulated_payment_status = 'pending';

CREATE TABLE IF NOT EXISTS public.shopsphere_inventory_reservations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL REFERENCES public.shopsphere_orders(id) ON DELETE CASCADE,
  product_id uuid NOT NULL REFERENCES public.shopsphere_products(id) ON DELETE RESTRICT,
  quantity integer NOT NULL CHECK (quantity > 0),
  reservation_status text NOT NULL DEFAULT 'reserved'
    CHECK (reservation_status IN ('reserved', 'released', 'fulfilled')),
  expires_at timestamptz NOT NULL,
  released_at timestamptz,
  fulfilled_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (order_id, product_id),
  CHECK (
    (reservation_status = 'reserved' AND released_at IS NULL AND fulfilled_at IS NULL)
    OR (reservation_status = 'released' AND released_at IS NOT NULL AND fulfilled_at IS NULL)
    OR (reservation_status = 'fulfilled' AND released_at IS NULL AND fulfilled_at IS NOT NULL)
  )
);

CREATE INDEX IF NOT EXISTS shopsphere_inventory_reservations_expiry_idx
  ON public.shopsphere_inventory_reservations (expires_at, order_id)
  WHERE reservation_status = 'reserved';
CREATE INDEX IF NOT EXISTS shopsphere_inventory_reservations_product_idx
  ON public.shopsphere_inventory_reservations (product_id)
  WHERE reservation_status = 'reserved';

CREATE TABLE IF NOT EXISTS public.shopsphere_checkout_requests (
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  idempotency_key uuid NOT NULL,
  request_hash bytea NOT NULL CHECK (octet_length(request_hash) = 32),
  order_id uuid NOT NULL UNIQUE
    REFERENCES public.shopsphere_orders(id) DEFERRABLE INITIALLY DEFERRED,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, idempotency_key)
);

ALTER TABLE public.shopsphere_inventory_reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_checkout_requests ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_inventory_reservations
  FROM PUBLIC, anon, authenticated;
REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_checkout_requests
  FROM PUBLIC, anon, authenticated;

-- No policies or grants are intentionally added for browser roles. Trusted
-- backend database access is required to read/write these internal tables.
