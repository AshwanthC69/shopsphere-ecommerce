/*
  Replace commerce foreign keys to Supabase's auth.users with an
  application-owned verified identity anchor. Existing Supabase auth data is
  used only to backfill UUIDs; no auth credentials or role data are copied.
*/

CREATE TABLE IF NOT EXISTS public.shopsphere_auth_identities (
  user_id uuid PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.shopsphere_auth_identities ENABLE ROW LEVEL SECURITY;
REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_auth_identities
  FROM PUBLIC, anon, authenticated;

DO $$
BEGIN
  IF to_regclass('auth.users') IS NOT NULL THEN
    EXECUTE 'INSERT INTO public.shopsphere_auth_identities (user_id)
             SELECT id FROM auth.users
             ON CONFLICT (user_id) DO NOTHING';
  END IF;
END
$$;

-- Backfill referenced UUIDs too, preserving every existing commerce record
-- even if a legacy local auth row was removed outside the normal FK path.
INSERT INTO public.shopsphere_auth_identities (user_id)
SELECT id FROM public.shopsphere_profiles
UNION
SELECT user_id FROM public.shopsphere_orders
UNION
SELECT user_id FROM public.shopsphere_checkout_requests
UNION
SELECT user_id FROM public.shopsphere_roles
ON CONFLICT (user_id) DO NOTHING;

-- Add and validate replacement constraints before removing the old foreign
-- keys. Their delete behavior matches the original constraints exactly.
DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shopsphere_profiles_identity_fkey'
      AND conrelid = 'public.shopsphere_profiles'::regclass
  ) THEN
    ALTER TABLE public.shopsphere_profiles
      ADD CONSTRAINT shopsphere_profiles_identity_fkey
      FOREIGN KEY (id) REFERENCES public.shopsphere_auth_identities(user_id)
      ON DELETE CASCADE NOT VALID;
  END IF;
END $$;
ALTER TABLE public.shopsphere_profiles
  VALIDATE CONSTRAINT shopsphere_profiles_identity_fkey;

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shopsphere_orders_identity_fkey'
      AND conrelid = 'public.shopsphere_orders'::regclass
  ) THEN
    ALTER TABLE public.shopsphere_orders
      ADD CONSTRAINT shopsphere_orders_identity_fkey
      FOREIGN KEY (user_id) REFERENCES public.shopsphere_auth_identities(user_id)
      ON DELETE RESTRICT NOT VALID;
  END IF;
END $$;
ALTER TABLE public.shopsphere_orders
  VALIDATE CONSTRAINT shopsphere_orders_identity_fkey;

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shopsphere_checkout_requests_identity_fkey'
      AND conrelid = 'public.shopsphere_checkout_requests'::regclass
  ) THEN
    ALTER TABLE public.shopsphere_checkout_requests
      ADD CONSTRAINT shopsphere_checkout_requests_identity_fkey
      FOREIGN KEY (user_id) REFERENCES public.shopsphere_auth_identities(user_id)
      ON DELETE CASCADE NOT VALID;
  END IF;
END $$;
ALTER TABLE public.shopsphere_checkout_requests
  VALIDATE CONSTRAINT shopsphere_checkout_requests_identity_fkey;

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'shopsphere_roles_identity_fkey'
      AND conrelid = 'public.shopsphere_roles'::regclass
  ) THEN
    ALTER TABLE public.shopsphere_roles
      ADD CONSTRAINT shopsphere_roles_identity_fkey
      FOREIGN KEY (user_id) REFERENCES public.shopsphere_auth_identities(user_id)
      ON DELETE CASCADE NOT VALID;
  END IF;
END $$;
ALTER TABLE public.shopsphere_roles
  VALIDATE CONSTRAINT shopsphere_roles_identity_fkey;

ALTER TABLE public.shopsphere_profiles
  DROP CONSTRAINT IF EXISTS shopsphere_profiles_id_fkey;
ALTER TABLE public.shopsphere_orders
  DROP CONSTRAINT IF EXISTS shopsphere_orders_user_id_fkey;
ALTER TABLE public.shopsphere_checkout_requests
  DROP CONSTRAINT IF EXISTS shopsphere_checkout_requests_user_id_fkey;
ALTER TABLE public.shopsphere_roles
  DROP CONSTRAINT IF EXISTS shopsphere_roles_user_id_fkey;

-- Supabase installations may run the backend with the trusted service_role.
-- RDS installations should run it as the table owner or grant INSERT to their
-- dedicated backend role; browser roles receive no access here.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'shopsphere_test_runner') THEN
    EXECUTE 'GRANT INSERT ON TABLE public.shopsphere_auth_identities TO shopsphere_test_runner';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
    EXECUTE 'GRANT INSERT ON TABLE public.shopsphere_auth_identities TO service_role';
  END IF;
END
$$;
