--
-- One-time bootstrap for a standalone PostgreSQL/AWS RDS database that does
-- not have Supabase-managed auth objects. Do not run against Supabase.
-- Run this before applying the repository's Supabase SQL migration sequence.
-- The auth.users table is only a compatibility stub for historical migration
-- references; commerce foreign keys move to shopsphere_auth_identities later.
--
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    CREATE ROLE anon NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    CREATE ROLE authenticated NOLOGIN;
  END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS auth;

CREATE TABLE IF NOT EXISTS auth.users (
  id uuid PRIMARY KEY
);
REVOKE ALL PRIVILEGES ON TABLE auth.users FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION auth.uid()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
  SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;

GRANT USAGE ON SCHEMA auth TO anon, authenticated;
GRANT EXECUTE ON FUNCTION auth.uid() TO anon, authenticated;
