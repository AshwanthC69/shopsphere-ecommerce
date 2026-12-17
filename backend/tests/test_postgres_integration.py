"""Real PostgreSQL checkout tests; only loopback *_test databases are allowed."""

from __future__ import annotations

import asyncio
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
from uuid import UUID, uuid4

import httpx
import psycopg
from app.auth import Principal
from app.config import Settings
from app.db import (
    AdminForbidden,
    DatabaseUnavailable,
    IdempotencyConflict,
    OrderRejected,
    create_order,
    get_customer_profile,
    list_all_orders,
    list_customer_orders,
    release_expired_reservations,
    save_customer_profile,
    update_order_status,
)
from app.main import app

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


async def run_inline(function, *args, **kwargs):
    return function(*args, **kwargs)


def http_request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def local_test_dsn() -> str:
    """Validate the test DSN before opening any database connection."""

    if not TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL is not configured")
    parsed = urlsplit(TEST_DATABASE_URL)
    database_name = unquote(parsed.path.lstrip("/"))
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("TEST_DATABASE_URL must use PostgreSQL")
    if parsed.hostname not in LOCAL_HOSTS:
        raise RuntimeError(
            "TEST_DATABASE_URL must point to localhost; remote hosts are refused"
        )
    if not database_name.endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL database name must end in _test")
    return TEST_DATABASE_URL


@unittest.skipUnless(
    TEST_DATABASE_URL, "set TEST_DATABASE_URL to a migrated localhost *_test database"
)
class PostgreSQLIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.database_url = local_test_dsn()
        try:
            with (
                psycopg.connect(cls.database_url, connect_timeout=3) as connection,
                connection.cursor() as cursor,
            ):
                cursor.execute("SELECT current_database()")
                database_name = cursor.fetchone()[0]
                if not database_name.endswith("_test"):
                    raise RuntimeError("Connected database is not a *_test database")
                required_tables = (
                    "public.shopsphere_orders",
                    "public.shopsphere_order_items",
                    "public.shopsphere_products",
                    "public.shopsphere_roles",
                    "public.shopsphere_auth_identities",
                    "public.shopsphere_inventory_reservations",
                    "public.shopsphere_checkout_requests",
                    "auth.users",
                )
                for table in required_tables:
                    cursor.execute("SELECT to_regclass(%s)", (table,))
                    if cursor.fetchone()[0] is None:
                        raise RuntimeError(
                            "Local test database is missing ShopSphere migrations"
                        )
        except RuntimeError:
            raise
        except psycopg.Error:
            raise RuntimeError(
                "Could not connect to the configured local ShopSphere test database"
            ) from None

    def setUp(self) -> None:
        self.user_id = uuid4()
        self.admin_id = uuid4()
        self.category_id = uuid4()
        self.product_id = uuid4()
        self.sku = f"IT-{uuid4().hex[:16]}"
        self.addCleanup(self._cleanup_test_data)

        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            # The customer deliberately has no local auth.users row. Checkout
            # and profile writes must create its app-owned identity themselves.
            cursor.execute(
                "INSERT INTO public.shopsphere_auth_identities (user_id) VALUES (%s)",
                (self.admin_id,),
            )
            cursor.execute(
                "INSERT INTO public.shopsphere_roles (user_id, role) VALUES (%s, 'admin')",
                (self.admin_id,),
            )
            cursor.execute(
                "INSERT INTO public.shopsphere_categories (id, name, slug) VALUES (%s, %s, %s)",
                (
                    self.category_id,
                    f"Integration {self.category_id}",
                    f"integration-{self.category_id}",
                ),
            )
            cursor.execute(
                """INSERT INTO public.shopsphere_products
                       (id, category_id, name, slug, sku, price_paise, stock_quantity)
                       VALUES (%s, %s, 'Integration product', %s, %s, 129900, 10)""",
                (
                    self.product_id,
                    self.category_id,
                    f"integration-{self.product_id}",
                    self.sku,
                ),
            )

    def _cleanup_test_data(self) -> None:
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "DELETE FROM public.shopsphere_checkout_requests WHERE user_id = ANY(%s)",
                ([self.user_id, self.admin_id],),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_orders WHERE user_id = ANY(%s)",
                ([self.user_id, self.admin_id],),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_profiles WHERE id = ANY(%s)",
                ([self.user_id, self.admin_id],),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_roles WHERE user_id = ANY(%s)",
                ([self.user_id, self.admin_id],),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_auth_identities WHERE user_id = ANY(%s)",
                ([self.user_id, self.admin_id],),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_products WHERE id = %s",
                (self.product_id,),
            )
            cursor.execute(
                "DELETE FROM public.shopsphere_categories WHERE id = %s",
                (self.category_id,),
            )

    def _checkout(self, key: UUID, quantity: int = 1):
        return create_order(
            self.database_url,
            3,
            self.user_id,
            key,
            [(self.product_id, quantity)],
            {
                "full_name": "Test Buyer",
                "address_line1": "1 Local Road",
                "city": "Test",
                "postal_code": "00001",
                "country": "India",
            },
            900,
        )

    def _stock(self) -> int:
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT stock_quantity FROM public.shopsphere_products WHERE id = %s",
                (self.product_id,),
            )
            return cursor.fetchone()[0]

    def _order_count(self) -> int:
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_orders WHERE user_id = %s",
                (self.user_id,),
            )
            return cursor.fetchone()[0]

    def _authenticated_api_request(self, method: str, path: str, **kwargs):
        settings = Settings(database_url=self.database_url, environment="test")
        with (
            patch("app.main._settings", return_value=settings),
            patch("app.main.verify_access_token", return_value=Principal(self.user_id)),
            patch("app.main.asyncio.to_thread", side_effect=run_inline),
        ):
            request_headers = {"Authorization": "Bearer test-token", **kwargs.pop("headers", {})}
            return http_request(method, path, headers=request_headers, **kwargs)

    def test_authenticated_profile_api_creates_local_identity(self) -> None:
        response = self._authenticated_api_request(
            "PUT",
            "/profile",
            json={"full_name": "Verified Buyer", "phone": "+919999999999"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"full_name": "Verified Buyer", "phone": "+919999999999"})
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_auth_identities WHERE user_id = %s",
                (self.user_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 1)

    def test_authenticated_checkout_api_creates_local_identity_and_order(self) -> None:
        payload = {
            "items": [{"product_id": str(self.product_id), "quantity": 1}],
            "shipping_address": {
                "full_name": "Verified Buyer",
                "phone": "+919999999999",
                "address_line1": "1 Local Road",
                "city": "Test",
                "state": "Test State",
                "postal_code": "000001",
                "country": "India",
            },
        }
        idempotency_key = str(uuid4())
        response = self._authenticated_api_request(
            "POST", "/orders", json=payload, headers={"Idempotency-Key": idempotency_key}
        )
        replay = self._authenticated_api_request(
            "POST", "/orders", json=payload, headers={"Idempotency-Key": idempotency_key}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(response.json()["id"], replay.json()["id"])
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_auth_identities WHERE user_id = %s",
                (self.user_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 1)
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_orders WHERE user_id = %s",
                (self.user_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 1)

    def test_customer_order_history_is_scoped_to_the_requested_owner(self) -> None:
        customer_order = self._checkout(uuid4()).order
        admin_order = create_order(
            self.database_url,
            3,
            self.admin_id,
            uuid4(),
            [(self.product_id, 1)],
            {"full_name": "Test Admin", "address_line1": "2 Local Road", "city": "Test",
             "postal_code": "00002", "country": "India"},
            900,
        ).order

        customer_history = list_customer_orders(self.database_url, 3, self.user_id)
        admin_history = list_customer_orders(self.database_url, 3, self.admin_id)

        self.assertEqual([order["id"] for order in customer_history], [customer_order["id"]])
        self.assertEqual([order["id"] for order in admin_history], [admin_order["id"]])

    def test_profile_and_checkout_sync_identity_without_auth_users_or_admin_role(self) -> None:
        profile = save_customer_profile(
            self.database_url, 3, self.user_id, "Test Buyer", "+919999999999"
        )
        self.assertEqual(profile["full_name"], "Test Buyer")
        self.assertEqual(get_customer_profile(self.database_url, 3, self.user_id), profile)

        key = uuid4()
        first = self._checkout(key)
        replay = self._checkout(key)
        self.assertEqual(first.order["id"], replay.order["id"])
        self.assertTrue(replay.replayed)

        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_auth_identities WHERE user_id = %s",
                (self.user_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 1)
            cursor.execute("SELECT count(*) FROM auth.users WHERE id = %s", (self.user_id,))
            self.assertEqual(cursor.fetchone()[0], 0)
            cursor.execute("SELECT role FROM public.shopsphere_roles WHERE user_id = %s", (self.user_id,))
            self.assertIsNone(cursor.fetchone())

    def test_concurrent_profile_identity_sync_is_idempotent(self) -> None:
        def save_profile(name: str):
            return save_customer_profile(
                self.database_url, 3, self.user_id, name, "+919999999999"
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(save_profile, ("Test Buyer A", "Test Buyer B")))
        self.assertEqual(len(results), 2)
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT count(*) FROM public.shopsphere_auth_identities WHERE user_id = %s",
                (self.user_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 1)
            cursor.execute("SELECT role FROM public.shopsphere_roles WHERE user_id = %s", (self.user_id,))
            self.assertIsNone(cursor.fetchone())

    def test_transaction_rolls_back_order_items_reservation_and_stock_on_failure(
        self,
    ) -> None:
        function_name = f"shopsphere_it_fail_{uuid4().hex}"
        trigger_name = f"shopsphere_it_trigger_{uuid4().hex}"
        try:
            with (
                psycopg.connect(self.database_url, connect_timeout=3) as connection,
                connection.cursor() as cursor,
            ):
                cursor.execute(
                    f"""CREATE FUNCTION public.{function_name}() RETURNS trigger
                            LANGUAGE plpgsql AS $$ BEGIN
                              IF NEW.id = '{self.product_id}'::uuid THEN
                                RAISE EXCEPTION 'intentional integration-test rollback';
                              END IF;
                              RETURN NEW;
                            END $$"""
                )
                cursor.execute(
                    f"CREATE TRIGGER {trigger_name} BEFORE UPDATE ON public.shopsphere_products "
                    f"FOR EACH ROW EXECUTE FUNCTION public.{function_name}()"
                )
            with self.assertRaises(DatabaseUnavailable):
                self._checkout(uuid4())
            self.assertEqual(self._stock(), 10)
            self.assertEqual(self._order_count(), 0)
        finally:
            with (
                psycopg.connect(self.database_url, connect_timeout=3) as connection,
                connection.cursor() as cursor,
            ):
                cursor.execute(
                    f"DROP TRIGGER IF EXISTS {trigger_name} ON public.shopsphere_products"
                )
                cursor.execute(f"DROP FUNCTION IF EXISTS public.{function_name}()")

    def test_concurrent_same_key_creates_one_order_and_one_reservation(self) -> None:
        key = uuid4()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _index: self._checkout(key), range(2)))
        self.assertEqual(results[0].order["id"], results[1].order["id"])
        self.assertCountEqual([result.replayed for result in results], [False, True])
        self.assertEqual(self._order_count(), 1)
        self.assertEqual(self._stock(), 9)

    def test_concurrent_different_keys_cannot_oversell_last_unit(self) -> None:
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "UPDATE public.shopsphere_products SET stock_quantity = 1 WHERE id = %s",
                (self.product_id,),
            )

        def checkout(key: UUID):
            try:
                return self._checkout(key)
            except OrderRejected:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(checkout, (uuid4(), uuid4())))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self._stock(), 0)
        self.assertEqual(self._order_count(), 1)

    def test_same_key_with_different_payload_conflicts_without_second_order(
        self,
    ) -> None:
        key = uuid4()
        result = self._checkout(key, quantity=1)
        with self.assertRaises(IdempotencyConflict):
            self._checkout(key, quantity=2)
        self.assertEqual(self._order_count(), 1)
        self.assertEqual(self._stock(), 9)
        self.assertFalse(result.replayed)

    def test_expiry_and_repeated_release_restore_stock_once(self) -> None:
        result = self._checkout(uuid4(), quantity=3)
        order_id = result.order["id"]
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "UPDATE public.shopsphere_orders "
                "SET reservation_expires_at = now() - interval '1 second' WHERE id = %s",
                (order_id,),
            )
            cursor.execute(
                "UPDATE public.shopsphere_inventory_reservations "
                "SET expires_at = now() - interval '1 second' WHERE order_id = %s",
                (order_id,),
            )
        self.assertEqual(release_expired_reservations(self.database_url, 3), 1)
        self.assertEqual(self._stock(), 10)
        self.assertEqual(release_expired_reservations(self.database_url, 3), 0)
        self.assertEqual(self._stock(), 10)
        with (
            psycopg.connect(self.database_url, connect_timeout=3) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT status FROM public.shopsphere_orders WHERE id = %s", (order_id,)
            )
            self.assertEqual(cursor.fetchone()[0], "cancelled")

    def test_non_admin_cannot_list_or_modify_orders(self) -> None:
        result = self._checkout(uuid4())
        with self.assertRaises(AdminForbidden):
            list_all_orders(self.database_url, 3, self.user_id)
        with self.assertRaises(AdminForbidden):
            update_order_status(
                self.database_url, 3, self.user_id, result.order["id"], "confirmed"
            )
        self.assertEqual(self._stock(), 9)

    def test_admin_status_transitions_and_cancellation_restock(self) -> None:
        result = self._checkout(uuid4(), quantity=2)
        order_id = result.order["id"]
        self.assertEqual(
            update_order_status(
                self.database_url, 3, self.admin_id, order_id, "confirmed"
            )["status"],
            "confirmed",
        )
        self.assertEqual(
            update_order_status(
                self.database_url, 3, self.admin_id, order_id, "processing"
            )["status"],
            "processing",
        )
        self.assertEqual(
            update_order_status(
                self.database_url, 3, self.admin_id, order_id, "cancelled"
            )["status"],
            "cancelled",
        )
        self.assertEqual(self._stock(), 10)
        with self.assertRaises(OrderRejected):
            update_order_status(
                self.database_url, 3, self.admin_id, order_id, "shipped"
            )

    def test_shipped_orders_fulfill_reservations_and_cannot_be_cancelled(self) -> None:
        result = self._checkout(uuid4(), quantity=2)
        order_id = result.order["id"]
        update_order_status(self.database_url, 3, self.admin_id, order_id, "confirmed")
        update_order_status(self.database_url, 3, self.admin_id, order_id, "processing")
        update_order_status(self.database_url, 3, self.admin_id, order_id, "shipped")
        with self.assertRaises(OrderRejected):
            update_order_status(
                self.database_url, 3, self.admin_id, order_id, "cancelled"
            )
        self.assertEqual(self._stock(), 8)


if __name__ == "__main__":
    unittest.main()
