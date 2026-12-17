/*
  Secure ShopSphere checkout and role assignment.

  Customer orders and items are now created only by trusted backend logic. The
  backend derives ownership from a Supabase Auth-verified access token, reads
  product prices and stock in a transaction, and inserts immutable snapshots.
  Keep backend database credentials private; never place them in the browser.

  Existing owner-scoped SELECT policies are retained. No customer role receives
  a write grant on the role table, so users cannot promote themselves. Admin
  assignments remain an operator-controlled server/database operation.
*/

REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_orders
  FROM PUBLIC, anon, authenticated;
REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_order_items
  FROM PUBLIC, anon, authenticated;
REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_roles
  FROM PUBLIC, anon, authenticated;

GRANT SELECT ON TABLE public.shopsphere_orders TO authenticated;
GRANT SELECT ON TABLE public.shopsphere_order_items TO authenticated;
GRANT SELECT ON TABLE public.shopsphere_roles TO authenticated;

DROP POLICY IF EXISTS "Users can create own orders" ON public.shopsphere_orders;
DROP POLICY IF EXISTS "Users can create own order items" ON public.shopsphere_order_items;

-- There are deliberately no INSERT/UPDATE/DELETE policies for these browser
-- roles. The explicit grant revocation above is the primary write boundary.

-- Role reads remain owner-scoped by the existing RLS policy. Writes are only
-- available to trusted database operators/backend credentials.
DROP POLICY IF EXISTS "Users can read own role" ON public.shopsphere_roles;
CREATE POLICY "Users can read own role" ON public.shopsphere_roles
  FOR SELECT TO authenticated USING (auth.uid() = user_id);
