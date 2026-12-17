"""Commerce API authorization and checkout validation tests; no database required."""

from __future__ import annotations

import asyncio
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import httpx
from app.auth import InvalidAccessToken, Principal
from app.db import (
    AdminForbidden,
    CheckoutResult,
    OrderNotFound,
    OrderRejected,
    create_order,
    list_customer_orders,
    save_customer_profile,
)
from app.main import (
    CreateOrderInput,
    UpdateStatusInput,
    admin_orders,
    admin_update_order_status,
    app,
    authenticated_user,
    create_customer_order,
    customer_order,
)
from fastapi import HTTPException, Response
from pydantic import ValidationError

CUSTOMER_ID = UUID("ad23681e-d339-49fc-94be-09513edcedf0")
OTHER_ID = UUID("ac23681e-d339-49fc-94be-09513edcedf1")
PRODUCT_ID = UUID("bc23681e-d339-49fc-94be-09513edcedf2")
ORDER_ID = UUID("cc23681e-d339-49fc-94be-09513edcedf3")
IDEMPOTENCY_KEY = UUID("dc23681e-d339-49fc-94be-09513edcedf4")
ADDRESS = {
    "full_name": "Asha Rao", "phone": "+919876543210", "address_line1": "12 Market Road", "city": "Pune",
    "state": "Maharashtra",
    "postal_code": "411001", "country": "India",
}


async def run_inline(function, *args, **kwargs):
    return function(*args, **kwargs)


def http_request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)
    return asyncio.run(send())


class OrderApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(os.environ, {
            "DATABASE_URL": "postgresql://backend:test@db.invalid/shop",
            "SUPABASE_URL": "https://auth.example.test",
            "SUPABASE_ANON_KEY": "public-test-key",
        }, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.offload_patch = patch("app.main.asyncio.to_thread", side_effect=run_inline)
        self.offload_patch.start()
        self.addCleanup(self.offload_patch.stop)

    def test_http_checkout_rejects_client_controlled_totals(self) -> None:
        body = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 1}], "shipping_address": ADDRESS,
                "total_paise": 1, "status": "delivered", "payment_status": "paid"}
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.create_order") as create:
            response = http_request("POST", "/orders", json=body, headers={
                "Authorization": "Bearer good", "Idempotency-Key": str(IDEMPOTENCY_KEY),
            })
        self.assertEqual(response.status_code, 422)
        create.assert_not_called()

    def test_http_checkout_uses_auth_verified_principal(self) -> None:
        body = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 2}], "shipping_address": ADDRESS}
        expected = {"id": str(ORDER_ID), "total_paise": 29900}
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)) as verify, \
             patch("app.main.create_order", return_value=CheckoutResult(expected, replayed=False)) as create:
            response = http_request("POST", "/orders", json=body, headers={
                "Authorization": "Bearer good", "Idempotency-Key": str(IDEMPOTENCY_KEY),
            })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), expected)
        verify.assert_called_once()
        self.assertEqual(create.call_args.args[2:4], (CUSTOMER_ID, IDEMPOTENCY_KEY))

    def test_http_idempotent_replay_returns_existing_order(self) -> None:
        body = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 2}], "shipping_address": ADDRESS}
        expected = {"id": str(ORDER_ID), "total_paise": 29900}
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.create_order", return_value=CheckoutResult(expected, replayed=True)) as create:
            response = http_request("POST", "/orders", json=body, headers={
                "Authorization": "Bearer good", "Idempotency-Key": str(IDEMPOTENCY_KEY),
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["idempotent-replay"], "true")
        self.assertEqual(response.json(), expected)
        create.assert_called_once()

    def test_http_admin_routes_reject_customer_role(self) -> None:
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.list_all_orders", side_effect=AdminForbidden) as list_orders:
            response = http_request("GET", "/admin/orders", headers={"Authorization": "Bearer customer"})
        self.assertEqual(response.status_code, 403)
        list_orders.assert_called_once()

    def test_missing_bearer_token_is_rejected(self) -> None:
        with patch("app.main.verify_access_token") as verify, self.assertRaises(HTTPException) as caught:
            asyncio.run(authenticated_user(None))
        self.assertEqual(caught.exception.status_code, 401)
        verify.assert_not_called()

    def test_authenticated_user_identity_comes_from_supabase_auth_response(self) -> None:
        credentials = type("Credentials", (), {"scheme": "Bearer", "credentials": "good-token"})()
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)) as verify:
            principal = asyncio.run(authenticated_user(credentials))
        self.assertEqual(principal.user_id, CUSTOMER_ID)
        verify.assert_called_once()

    def test_profile_get_uses_verified_customer_id(self) -> None:
        profile = {"full_name": "Asha Rao", "phone": "+919876543210"}
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.get_customer_profile", return_value=profile) as get_profile:
            response = http_request("GET", "/profile", headers={"Authorization": "Bearer customer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), profile)
        self.assertEqual(get_profile.call_args.args[2], CUSTOMER_ID)

    def test_profile_update_uses_verified_customer_id_and_validates_fields(self) -> None:
        profile = {"full_name": "Asha Rao", "phone": "+919876543210"}
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.save_customer_profile", return_value=profile) as save_profile:
            response = http_request("PUT", "/profile", json=profile, headers={"Authorization": "Bearer customer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), profile)
        self.assertEqual(save_profile.call_args.args[2:], (CUSTOMER_ID, "Asha Rao", "+919876543210"))

    def test_profile_routes_require_authentication(self) -> None:
        with patch("app.main.get_customer_profile") as get_profile:
            response = http_request("GET", "/profile")
        self.assertEqual(response.status_code, 401)
        get_profile.assert_not_called()

    def test_invalid_token_cannot_create_a_local_identity(self) -> None:
        profile = {"full_name": "Asha Rao", "phone": "+919876543210"}
        with patch("app.main.verify_access_token", side_effect=InvalidAccessToken), \
             patch("app.main.save_customer_profile") as save_profile:
            response = http_request("PUT", "/profile", json=profile, headers={"Authorization": "Bearer invalid"})
        self.assertEqual(response.status_code, 401)
        save_profile.assert_not_called()

    def test_client_cannot_supply_order_totals_status_or_payment_state(self) -> None:
        body = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 1}], "shipping_address": ADDRESS,
                "total_paise": 1, "status": "delivered", "payment_status": "paid"}
        with patch("app.main.create_order") as create, self.assertRaises(ValidationError):
            CreateOrderInput.model_validate(body)
        create.assert_not_called()

    def test_valid_checkout_uses_verified_owner_and_only_product_ids_and_quantities(self) -> None:
        body = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 2}], "shipping_address": ADDRESS}
        expected = {"id": str(ORDER_ID), "total_paise": 29900}
        with patch("app.main.create_order", return_value=CheckoutResult(expected, replayed=False)) as create:
            response = Response()
            result = asyncio.run(create_customer_order(
                CreateOrderInput.model_validate(body), Principal(CUSTOMER_ID), response, IDEMPOTENCY_KEY
            ))
        self.assertEqual(result, expected)
        self.assertEqual(response.status_code, 201)
        args = create.call_args.args
        self.assertEqual(args[2:4], (CUSTOMER_ID, IDEMPOTENCY_KEY))
        self.assertEqual(args[4], [(PRODUCT_ID, 2)])
        self.assertEqual(args[5], ADDRESS)
        self.assertEqual(args[6], 900)

    def test_duplicate_products_and_invalid_quantities_are_rejected(self) -> None:
        duplicated = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 1}] * 2,
                      "shipping_address": ADDRESS}
        too_many = {"items": [{"product_id": str(PRODUCT_ID), "quantity": 100}],
                    "shipping_address": ADDRESS}
        with patch("app.main.create_order") as create:
            with self.assertRaises(ValidationError):
                CreateOrderInput.model_validate(duplicated)
            with self.assertRaises(ValidationError):
                CreateOrderInput.model_validate(too_many)
        create.assert_not_called()

    def test_order_not_found_does_not_disclose_other_owners_order(self) -> None:
        with patch("app.main.get_customer_order", side_effect=OrderNotFound), \
             self.assertRaises(HTTPException) as caught:
            asyncio.run(customer_order(ORDER_ID, Principal(CUSTOMER_ID)))
        self.assertEqual(caught.exception.status_code, 404)

    def test_order_lookup_is_scoped_to_the_verified_customer_id(self) -> None:
        with patch("app.main.get_customer_order", return_value={"id": str(ORDER_ID)}) as lookup:
            result = asyncio.run(customer_order(ORDER_ID, Principal(CUSTOMER_ID)))
        self.assertEqual(result, {"id": str(ORDER_ID)})
        self.assertEqual(lookup.call_args.args[2:], (CUSTOMER_ID, ORDER_ID))

    def test_order_history_uses_verified_customer_and_returns_list(self) -> None:
        expected = [{"id": str(ORDER_ID), "items": []}]
        with patch("app.main.verify_access_token", return_value=Principal(CUSTOMER_ID)), \
             patch("app.main.list_customer_orders", return_value=expected) as list_orders:
            response = http_request("GET", "/orders", headers={"Authorization": "Bearer customer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)
        self.assertEqual(list_orders.call_args.args[2], CUSTOMER_ID)

    def test_admin_endpoint_requires_database_role_check(self) -> None:
        with patch("app.main.list_all_orders", side_effect=AdminForbidden) as list_orders, \
             self.assertRaises(HTTPException) as caught:
            asyncio.run(admin_orders(Principal(CUSTOMER_ID)))
        self.assertEqual(caught.exception.status_code, 403)
        list_orders.assert_called_once()

    def test_admin_role_is_checked_before_admin_status_change(self) -> None:
        updated = {"id": str(ORDER_ID), "status": "confirmed"}
        with patch("app.main.update_order_status", return_value=updated) as update:
            result = asyncio.run(admin_update_order_status(
                ORDER_ID, UpdateStatusInput(status="confirmed"), Principal(CUSTOMER_ID)))
        self.assertEqual(result, updated)
        self.assertEqual(update.call_args.args[2:], (CUSTOMER_ID, ORDER_ID, "confirmed"))

    def test_customers_cannot_change_simulated_payment_state_through_admin_api(self) -> None:
        with patch("app.main.update_order_status") as update, \
             self.assertRaises(ValidationError):
            UpdateStatusInput.model_validate({"status": "paid"})
        update.assert_not_called()


class FakeCursor:
    def __init__(self, products):
        self.products = products
        self.calls = []
        self.result = None
        self.return_no_order = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, query, params):
        self.calls.append((query, params))
        if "FROM public.shopsphere_products" in query and "FOR UPDATE" in query:
            requested = set(params[0])
            self.result = [product for product in self.products if product["id"] in requested]
        elif "INSERT INTO public.shopsphere_checkout_requests" in query:
            self.result = {"order_id": params[3]}
        elif "INSERT INTO public.shopsphere_auth_identities" in query:
            self.result = None
        elif "INSERT INTO public.shopsphere_profiles" in query:
            self.result = {"full_name": params[1], "phone": params[2]}
        elif "INSERT INTO public.shopsphere_orders" in query:
            self.result = {
                "id": params[0], "status": "pending", "subtotal_paise": params[2],
                "shipping_paise": params[3], "total_paise": params[4],
                "simulated_payment_status": "pending", "created_at": "now",
                "reservation_expires_at": "expiry",
            }
        elif "UPDATE public.shopsphere_products" in query:
            self.result = {"stock_quantity": 3}
        elif "ORDER BY o.created_at DESC" in query:
            pass
        elif "jsonb_build_object" in query:
            self.result = None if self.return_no_order else {
                "order_data": {"id": str(ORDER_ID), "payment_status": "pending"}
            }

    def fetchall(self):
        return self.result

    def fetchone(self):
        return self.result


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def cursor(self, **_kwargs):
        return self.fake_cursor


class CheckoutDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cursor = FakeCursor([{"id": PRODUCT_ID, "name": "Notebook", "price_paise": 129900,
                                   "stock_quantity": 5}])
        self.connection = FakeConnection(self.cursor)
        self.connect_patch = patch("psycopg.connect", return_value=self.connection)
        self.connect_patch.start()
        self.addCleanup(self.connect_patch.stop)

    def test_order_prices_and_totals_come_from_locked_database_rows(self) -> None:
        result = create_order("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID,
                              IDEMPOTENCY_KEY, [(PRODUCT_ID, 2)], ADDRESS, 900)
        order_insert = next(call for call in self.cursor.calls if "INSERT INTO public.shopsphere_orders" in call[0])
        item_insert = next(call for call in self.cursor.calls if "INSERT INTO public.shopsphere_order_items" in call[0])
        self.assertEqual(order_insert[1][2:5], (259800, 0, 259800))
        self.assertEqual(item_insert[1][3:], (129900, 2))
        self.assertEqual(result.order["payment_status"], "pending")
        self.assertIn("INSERT INTO public.shopsphere_auth_identities", self.cursor.calls[0][0])
        self.assertEqual(self.cursor.calls[0][1], (CUSTOMER_ID,))
        product_lock = next(query for query, _ in self.cursor.calls if "FROM public.shopsphere_products" in query)
        self.assertIn("FOR UPDATE", product_lock)
        self.assertTrue(any("shopsphere_inventory_reservations" in query for query, _ in self.cursor.calls))

    def test_profile_save_syncs_verified_identity_in_the_same_transaction(self) -> None:
        profile = save_customer_profile(
            "postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID, "Asha Rao", "+919876543210"
        )
        self.assertEqual(profile, {"full_name": "Asha Rao", "phone": "+919876543210"})
        self.assertEqual(len(self.cursor.calls), 2)
        self.assertIn("INSERT INTO public.shopsphere_auth_identities", self.cursor.calls[0][0])
        self.assertIn("ON CONFLICT (user_id) DO NOTHING", self.cursor.calls[0][0])
        self.assertEqual(self.cursor.calls[0][1], (CUSTOMER_ID,))
        self.assertIn("INSERT INTO public.shopsphere_profiles", self.cursor.calls[1][0])

    def test_repeated_profile_saves_use_idempotent_identity_upsert(self) -> None:
        save_customer_profile("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID, "Asha", "+919876543210")
        save_customer_profile("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID, "Asha Rao", "+919876543210")
        identity_inserts = [query for query, _ in self.cursor.calls if "shopsphere_auth_identities" in query]
        self.assertEqual(len(identity_inserts), 2)
        self.assertTrue(all("ON CONFLICT (user_id) DO NOTHING" in query for query in identity_inserts))

    def test_order_rejected_when_product_is_missing(self) -> None:
        self.cursor.products = []
        with self.assertRaises(OrderRejected):
            create_order("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID,
                         IDEMPOTENCY_KEY, [(PRODUCT_ID, 1)], ADDRESS, 900)
        self.assertFalse(any("INSERT INTO public.shopsphere_orders" in query for query, _ in self.cursor.calls))

    def test_order_rejected_when_stock_is_insufficient(self) -> None:
        with self.assertRaises(OrderRejected):
            create_order("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID,
                         IDEMPOTENCY_KEY, [(PRODUCT_ID, 6)], ADDRESS, 900)
        self.assertFalse(any("INSERT INTO public.shopsphere_orders" in query for query, _ in self.cursor.calls))

    def test_order_query_uses_customer_owner_predicate(self) -> None:
        from app.db import get_customer_order

        self.cursor.return_no_order = True
        with patch("psycopg.connect", return_value=self.connection), self.assertRaises(OrderNotFound):
            get_customer_order("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID, ORDER_ID)
        query, params = self.cursor.calls[-1]
        self.assertIn("WHERE o.user_id = %s AND o.id = %s", query)
        self.assertEqual(params, (CUSTOMER_ID, ORDER_ID))

    def test_order_history_query_uses_owner_filter_and_optional_reservation_column(self) -> None:
        from app.db import ORDER_JSON_SQL

        self.cursor.result = [{"order_data": {"id": str(ORDER_ID)}}]
        result = list_customer_orders("postgresql://backend:test@db.invalid/shop", 3, CUSTOMER_ID)
        query, params = self.cursor.calls[-1]
        self.assertEqual(result, [{"id": str(ORDER_ID)}])
        self.assertIn("WHERE o.user_id = %s ORDER BY o.created_at DESC", query)
        self.assertEqual(params, (CUSTOMER_ID,))
        self.assertIn("to_jsonb(o) -> 'reservation_expires_at'", ORDER_JSON_SQL)
        self.assertNotIn("'reservation_expires_at', o.reservation_expires_at", ORDER_JSON_SQL)


class MigrationSecurityTests(unittest.TestCase):
    def test_browser_roles_have_no_order_or_role_write_grants(self) -> None:
        migration = (Path(__file__).parents[2] / "supabase/migrations/20261204120000_secure_shopsphere_checkout.sql").read_text()
        self.assertIn("REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_orders", migration)
        self.assertIn("REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_order_items", migration)
        self.assertIn("REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_roles", migration)
        self.assertIn('DROP POLICY IF EXISTS "Users can create own orders"', migration)
        self.assertIn('DROP POLICY IF EXISTS "Users can create own order items"', migration)
        self.assertNotIn("GRANT INSERT", migration)
        self.assertNotIn("GRANT UPDATE", migration)

    def test_phase_1_1_migration_secures_internal_tables_and_constraints(self) -> None:
        migration = (Path(__file__).parents[2] / "supabase/migrations/20261204130000_checkout_reservations_and_idempotency.sql").read_text()
        self.assertIn("PRIMARY KEY (user_id, idempotency_key)", migration)
        self.assertIn("UNIQUE (order_id, product_id)", migration)
        self.assertIn("reservation_status IN ('reserved', 'released', 'fulfilled')", migration)
        self.assertIn("ENABLE ROW LEVEL SECURITY", migration)
        self.assertIn("FROM PUBLIC, anon, authenticated", migration)
        self.assertIn("shopsphere_orders_pending_reservation_expiry_idx", migration)


class IdentityMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        repository = Path(__file__).parents[2]
        cls.migration = (repository / "supabase/migrations/20261207120000_shopsphere_auth_identities.sql").read_text()
        cls.bootstrap = (repository / "backend/sql/postgres_auth_compat_bootstrap.sql").read_text()

    def test_identity_table_is_minimal_and_auth_backfill_is_conditional(self) -> None:
        self.assertIn("CREATE TABLE IF NOT EXISTS public.shopsphere_auth_identities", self.migration)
        self.assertIn("user_id uuid PRIMARY KEY", self.migration)
        self.assertIn("created_at timestamptz NOT NULL DEFAULT now()", self.migration)
        self.assertIn("IF to_regclass('auth.users') IS NOT NULL", self.migration)
        self.assertIn("SELECT id FROM auth.users", self.migration)
        self.assertNotIn("password", self.migration.lower())
        self.assertNotIn("email", self.migration.lower())
        self.assertNotIn("DROP TABLE", self.migration.upper())
        self.assertNotIn("DELETE FROM", self.migration.upper())

    def test_all_existing_customer_foreign_keys_are_repointed_with_delete_rules(self) -> None:
        expected_constraints = {
            "shopsphere_profiles_identity_fkey": "ON DELETE CASCADE",
            "shopsphere_orders_identity_fkey": "ON DELETE RESTRICT",
            "shopsphere_checkout_requests_identity_fkey": "ON DELETE CASCADE",
            "shopsphere_roles_identity_fkey": "ON DELETE CASCADE",
        }
        for name, behavior in expected_constraints.items():
            constraint_definition = self.migration.split(name, maxsplit=1)[1]
            self.assertIn(behavior, constraint_definition)
        self.assertLess(
            self.migration.index("VALIDATE CONSTRAINT shopsphere_roles_identity_fkey"),
            self.migration.index("DROP CONSTRAINT IF EXISTS shopsphere_profiles_id_fkey"),
        )

    def test_browser_roles_cannot_write_identity_table(self) -> None:
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.migration)
        self.assertIn(
            "REVOKE ALL PRIVILEGES ON TABLE public.shopsphere_auth_identities\n  FROM PUBLIC, anon, authenticated",
            self.migration,
        )
        self.assertIn("GRANT INSERT ON TABLE public.shopsphere_auth_identities TO service_role", self.migration)

    def test_rds_bootstrap_supplies_only_historical_auth_compatibility_objects(self) -> None:
        self.assertIn("CREATE ROLE anon NOLOGIN", self.bootstrap)
        self.assertIn("CREATE ROLE authenticated NOLOGIN", self.bootstrap)
        self.assertIn("CREATE SCHEMA IF NOT EXISTS auth", self.bootstrap)
        self.assertIn("CREATE TABLE IF NOT EXISTS auth.users", self.bootstrap)
        self.assertIn("id uuid PRIMARY KEY", self.bootstrap)
        self.assertIn("CREATE OR REPLACE FUNCTION auth.uid()", self.bootstrap)
        self.assertNotIn("password", self.bootstrap.lower())
        self.assertIn("Do not run against Supabase", self.bootstrap)


if __name__ == "__main__":
    unittest.main()
