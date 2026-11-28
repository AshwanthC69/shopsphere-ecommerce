/*
# Create ShopSphere core commerce schema

1. New Tables
- `shopsphere_roles` — application roles used to distinguish customers and administrators.
- `shopsphere_profiles` — customer profile records linked to Supabase Auth users.
- `shopsphere_categories` — the six public product categories.
- `shopsphere_products` — catalogue records, prices, stock, ratings, image paths, and featured flags.
- `shopsphere_orders` — customer orders and lifecycle status.
- `shopsphere_order_items` — immutable product snapshots captured at checkout.

2. Important Columns
- Products use integer paise values so money calculations remain exact.
- Order items keep the product name and unit price at purchase time so history stays accurate if a product changes later.
- Profile role is stored in `shopsphere_roles`, not in user-editable profile metadata.

3. Security
- Row Level Security is enabled on every table.
- Catalogue categories and products are publicly readable for the storefront.
- Customer profiles and orders are restricted to their authenticated owner.
- Product and order administration is reserved for server-side service-role operations; no privileged write access is granted to the browser.
- Grants are limited to the roles and verbs required by the policies.

4. Notes
- This migration intentionally does not create or seed Auth users.
- Product image paths point to the supplied public image assets and can later be replaced with private storage paths without changing order history.
*/

CREATE TABLE IF NOT EXISTS public.shopsphere_roles (
  user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  role text NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'admin')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.shopsphere_profiles (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name text NOT NULL DEFAULT '',
  phone text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.shopsphere_categories (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL UNIQUE,
  slug text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.shopsphere_products (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  category_id uuid NOT NULL REFERENCES public.shopsphere_categories(id),
  name text NOT NULL,
  slug text NOT NULL UNIQUE,
  description text NOT NULL DEFAULT '',
  sku text NOT NULL UNIQUE,
  price_paise integer NOT NULL CHECK (price_paise >= 0),
  stock_quantity integer NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
  image_path text NOT NULL DEFAULT '',
  rating numeric(2,1) NOT NULL DEFAULT 0 CHECK (rating >= 0 AND rating <= 5),
  is_featured boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.shopsphere_orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users(id) ON DELETE RESTRICT,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'processing', 'shipped', 'delivered', 'cancelled')),
  subtotal_paise integer NOT NULL CHECK (subtotal_paise >= 0),
  shipping_paise integer NOT NULL DEFAULT 0 CHECK (shipping_paise >= 0),
  total_paise integer NOT NULL CHECK (total_paise >= 0),
  shipping_address jsonb NOT NULL DEFAULT '{}'::jsonb,
  simulated_payment_status text NOT NULL DEFAULT 'pending' CHECK (simulated_payment_status IN ('pending', 'paid', 'failed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.shopsphere_order_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid NOT NULL REFERENCES public.shopsphere_orders(id) ON DELETE CASCADE,
  product_id uuid REFERENCES public.shopsphere_products(id) ON DELETE SET NULL,
  product_name text NOT NULL,
  unit_price_paise integer NOT NULL CHECK (unit_price_paise >= 0),
  quantity integer NOT NULL CHECK (quantity > 0),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS shopsphere_products_category_idx ON public.shopsphere_products(category_id);
CREATE INDEX IF NOT EXISTS shopsphere_products_featured_idx ON public.shopsphere_products(is_featured);
CREATE INDEX IF NOT EXISTS shopsphere_orders_user_idx ON public.shopsphere_orders(user_id);
CREATE INDEX IF NOT EXISTS shopsphere_orders_status_idx ON public.shopsphere_orders(status);
CREATE INDEX IF NOT EXISTS shopsphere_order_items_order_idx ON public.shopsphere_order_items(order_id);

ALTER TABLE public.shopsphere_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopsphere_order_items ENABLE ROW LEVEL SECURITY;

GRANT SELECT ON public.shopsphere_categories, public.shopsphere_products TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.shopsphere_profiles TO authenticated;
GRANT SELECT ON public.shopsphere_roles TO authenticated;
GRANT SELECT, INSERT ON public.shopsphere_orders TO authenticated;
GRANT SELECT, INSERT ON public.shopsphere_order_items TO authenticated;

DROP POLICY IF EXISTS "Public can read categories" ON public.shopsphere_categories;
CREATE POLICY "Public can read categories" ON public.shopsphere_categories FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "Public can read products" ON public.shopsphere_products;
CREATE POLICY "Public can read products" ON public.shopsphere_products FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "Users can read own role" ON public.shopsphere_roles;
CREATE POLICY "Users can read own role" ON public.shopsphere_roles FOR SELECT TO authenticated USING (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users can read own profile" ON public.shopsphere_profiles;
CREATE POLICY "Users can read own profile" ON public.shopsphere_profiles FOR SELECT TO authenticated USING (auth.uid() = id);
DROP POLICY IF EXISTS "Users can create own profile" ON public.shopsphere_profiles;
CREATE POLICY "Users can create own profile" ON public.shopsphere_profiles FOR INSERT TO authenticated WITH CHECK (auth.uid() = id);
DROP POLICY IF EXISTS "Users can update own profile" ON public.shopsphere_profiles;
CREATE POLICY "Users can update own profile" ON public.shopsphere_profiles FOR UPDATE TO authenticated USING (auth.uid() = id) WITH CHECK (auth.uid() = id);
DROP POLICY IF EXISTS "Users can read own orders" ON public.shopsphere_orders;
CREATE POLICY "Users can read own orders" ON public.shopsphere_orders FOR SELECT TO authenticated USING (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users can create own orders" ON public.shopsphere_orders;
CREATE POLICY "Users can create own orders" ON public.shopsphere_orders FOR INSERT TO authenticated WITH CHECK (auth.uid() = user_id);
DROP POLICY IF EXISTS "Users can read own order items" ON public.shopsphere_order_items;
CREATE POLICY "Users can read own order items" ON public.shopsphere_order_items FOR SELECT TO authenticated USING (EXISTS (SELECT 1 FROM public.shopsphere_orders WHERE shopsphere_orders.id = shopsphere_order_items.order_id AND shopsphere_orders.user_id = auth.uid()));
DROP POLICY IF EXISTS "Users can create own order items" ON public.shopsphere_order_items;
CREATE POLICY "Users can create own order items" ON public.shopsphere_order_items FOR INSERT TO authenticated WITH CHECK (EXISTS (SELECT 1 FROM public.shopsphere_orders WHERE shopsphere_orders.id = shopsphere_order_items.order_id AND shopsphere_orders.user_id = auth.uid()));