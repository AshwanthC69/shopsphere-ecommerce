"""PostgreSQL health checks and trusted commerce operations."""

from __future__ import annotations

import hashlib
import json
from contextlib import closing
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4


class DatabaseUnavailable(RuntimeError):
    """Safe-to-report database health failure."""


class OrderRejected(ValueError):
    """The requested items cannot be purchased at this time."""


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different checkout request."""


class OrderNotFound(LookupError):
    """No order is visible to the requesting customer."""


class AdminForbidden(PermissionError):
    """The authenticated user does not have the admin role."""


def _ensure_customer_identity(cursor: Any, user_id: UUID) -> None:
    """Anchor an already verified UUID in the same transaction as its write."""

    cursor.execute(
        """INSERT INTO public.shopsphere_auth_identities (user_id)
           VALUES (%s)
           ON CONFLICT (user_id) DO NOTHING""",
        (user_id,),
    )


def get_customer_profile(database_url: str | None, connect_timeout: int, user_id: UUID) -> dict[str, Any]:
    """Load only the profile identified by the verified customer principal."""

    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                "SELECT full_name, phone FROM public.shopsphere_profiles WHERE id = %s",
                (user_id,),
            )
            profile = cursor.fetchone()
            return profile or {"full_name": "", "phone": None}
    except Exception as exc:
        raise DatabaseUnavailable("customer profile could not be loaded") from exc


def save_customer_profile(
    database_url: str | None,
    connect_timeout: int,
    user_id: UUID,
    full_name: str,
    phone: str,
) -> dict[str, Any]:
    """Create or update the profile belonging to the verified customer."""

    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
            _ensure_customer_identity(cursor, user_id)
            cursor.execute(
                """INSERT INTO public.shopsphere_profiles (id, full_name, phone)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (id) DO UPDATE
                   SET full_name = EXCLUDED.full_name, phone = EXCLUDED.phone, updated_at = now()
                   RETURNING full_name, phone""",
                (user_id, full_name, phone),
            )
            profile = cursor.fetchone()
            if profile is None:
                raise DatabaseUnavailable("customer profile could not be saved")
            return profile
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("customer profile could not be saved") from exc


@dataclass(frozen=True, slots=True)
class CheckoutResult:
    order: dict[str, Any]
    replayed: bool


ORDER_JSON_SQL = """
SELECT jsonb_build_object(
  'id', o.id, 'status', o.status, 'subtotal_paise', o.subtotal_paise,
  'shipping_paise', o.shipping_paise, 'total_paise', o.total_paise,
  'reservation_expires_at', to_jsonb(o) -> 'reservation_expires_at',
  'shipping_address', o.shipping_address,
  'payment_status', o.simulated_payment_status,
  'created_at', o.created_at, 'updated_at', o.updated_at,
  'items', COALESCE((
    SELECT jsonb_agg(jsonb_build_object(
      'product_id', i.product_id, 'product_name', i.product_name,
      'unit_price_paise', i.unit_price_paise, 'quantity', i.quantity
    ) ORDER BY i.created_at)
    FROM public.shopsphere_order_items AS i WHERE i.order_id = o.id
  ), '[]'::jsonb)
) AS order_data
FROM public.shopsphere_orders AS o
"""


def _connect(database_url: str | None, connect_timeout: int):
    if not database_url:
        raise DatabaseUnavailable("database connection is not configured")
    try:
        import psycopg
    except ImportError as exc:
        raise DatabaseUnavailable("PostgreSQL driver is unavailable") from exc
    return psycopg.connect(database_url, connect_timeout=connect_timeout)


def check_database(database_url: str | None, connect_timeout: int = 3) -> None:
    """Execute a trivial query, raising a generic error on any failure.

    The driver import is lazy so the API can serve liveness and report missing
    runtime dependencies clearly during local setup.
    """

    try:
        with closing(_connect(database_url, connect_timeout)) as connection, connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                if result != (1,):
                    raise DatabaseUnavailable("database health query returned an unexpected result")
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        # Do not propagate driver exception text: it can contain host/user details.
        raise DatabaseUnavailable("database connection or health query failed") from exc


def list_public_products(
    database_url: str | None,
    connect_timeout: int,
    search: str | None,
    category_slug: str | None,
    sort: str,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """Read a validated, paginated catalog page from PostgreSQL."""

    from psycopg.rows import dict_row

    if not 1 <= limit <= 100 or not 0 <= offset <= 1_000_000:
        raise ValueError("Catalog pagination is outside the supported range")
    ordering = {
        "featured": "p.is_featured DESC, p.name ASC, p.id",
        "name": "p.name ASC, p.id",
        "price_asc": "p.price_paise ASC, p.id",
        "price_desc": "p.price_paise DESC, p.id",
        "rating": "p.rating DESC, p.name ASC, p.id",
    }
    if sort not in ordering:
        raise ValueError("Catalog sort option is invalid")

    conditions: list[str] = []
    parameters: list[Any] = []
    if search:
        conditions.append(
            "strpos(lower(concat_ws(' ', p.name, p.description, c.name)), lower(%s)) > 0"
        )
        parameters.append(search)
    if category_slug:
        conditions.append("c.slug = %s")
        parameters.append(category_slug)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query_parameters = tuple(parameters)

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute(
                f"""SELECT count(*) AS total
                    FROM public.shopsphere_products AS p
                    JOIN public.shopsphere_categories AS c ON c.id = p.category_id
                    {where_clause}""",
                query_parameters,
            )
            total = cursor.fetchone()["total"]
            cursor.execute(
                f"""SELECT p.id, p.name, p.description, p.price_paise, p.image_path,
                           p.rating, p.is_featured, (p.stock_quantity > 0) AS stock_available,
                           c.id AS category_id, c.name AS category_name, c.slug AS category_slug
                    FROM public.shopsphere_products AS p
                    JOIN public.shopsphere_categories AS c ON c.id = p.category_id
                    {where_clause}
                    ORDER BY {ordering[sort]}
                    LIMIT %s OFFSET %s""",
                (*parameters, limit, offset),
            )
            return {
                "items": cursor.fetchall(),
                "total": total,
                "limit": limit,
                "offset": offset,
            }
    except Exception as exc:
        raise DatabaseUnavailable("catalog could not be loaded") from exc


def create_order(
    database_url: str | None,
    connect_timeout: int,
    user_id: UUID,
    idempotency_key: UUID,
    items: list[tuple[UUID, int]],
    shipping_address: dict[str, Any],
    reservation_seconds: int,
) -> CheckoutResult:
    """Idempotently create an order and reserve its stock in one transaction."""

    from psycopg.rows import dict_row
    from psycopg.types.json import Jsonb

    product_ids = [product_id for product_id, _ in items]
    quantities = {product_id: quantity for product_id, quantity in items}
    canonical_request = json.dumps(
        {
            "items": sorted((str(product_id), quantity) for product_id, quantity in items),
            "shipping_address": shipping_address,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    request_hash = hashlib.sha256(canonical_request).digest()
    candidate_order_id = uuid4()
    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                _ensure_customer_identity(cursor, user_id)
                cursor.execute(
                    """INSERT INTO public.shopsphere_checkout_requests
                       (user_id, idempotency_key, request_hash, order_id)
                       VALUES (%s, %s, %s, %s)
                       ON CONFLICT (user_id, idempotency_key) DO NOTHING
                       RETURNING order_id""",
                    (user_id, idempotency_key, request_hash, candidate_order_id),
                )
                claim = cursor.fetchone()
                if claim is None:
                    cursor.execute(
                        """SELECT request_hash, order_id
                           FROM public.shopsphere_checkout_requests
                           WHERE user_id = %s AND idempotency_key = %s FOR UPDATE""",
                        (user_id, idempotency_key),
                    )
                    existing = cursor.fetchone()
                    if existing is None:
                        raise DatabaseUnavailable("idempotency record could not be loaded")
                    if existing["request_hash"] != request_hash:
                        raise IdempotencyConflict("Idempotency key was used for a different request")
                    cursor.execute(
                        ORDER_JSON_SQL + " WHERE o.user_id = %s AND o.id = %s",
                        (user_id, existing["order_id"]),
                    )
                    row = cursor.fetchone()
                    if row is None:
                        raise DatabaseUnavailable("idempotent order record is missing")
                    return CheckoutResult(order=row["order_data"], replayed=True)

                cursor.execute(
                    """SELECT id, name, price_paise, stock_quantity
                       FROM public.shopsphere_products
                       WHERE id = ANY(%s) ORDER BY id FOR UPDATE""",
                    (product_ids,),
                )
                products = {row["id"]: row for row in cursor.fetchall()}
                if len(products) != len(product_ids):
                    raise OrderRejected("One or more products are unavailable")
                for product_id, quantity in quantities.items():
                    product = products[product_id]
                    if product["stock_quantity"] < quantity:
                        raise OrderRejected(f"Insufficient stock for {product['name']}")

                subtotal = sum(products[product_id]["price_paise"] * quantity for product_id, quantity in items)
                shipping = 0 if subtotal == 0 or subtotal > 250000 else 14900
                if subtotal + shipping > 2147483647:
                    raise OrderRejected("Order total exceeds the supported limit")
                cursor.execute(
                    """INSERT INTO public.shopsphere_orders
                       (id, user_id, subtotal_paise, shipping_paise, total_paise,
                        shipping_address, reservation_expires_at)
                       VALUES (%s, %s, %s, %s, %s, %s,
                               now() + (%s * interval '1 second'))
                       RETURNING id, status, subtotal_paise, shipping_paise, total_paise,
                                 simulated_payment_status, created_at, reservation_expires_at""",
                    (candidate_order_id, user_id, subtotal, shipping, subtotal + shipping,
                     Jsonb(shipping_address), reservation_seconds),
                )
                order = cursor.fetchone()
                for product_id, quantity in items:
                    product = products[product_id]
                    cursor.execute(
                        """INSERT INTO public.shopsphere_order_items
                           (order_id, product_id, product_name, unit_price_paise, quantity)
                           VALUES (%s, %s, %s, %s, %s)""",
                        (order["id"], product_id, product["name"], product["price_paise"], quantity),
                    )
                    cursor.execute(
                        """UPDATE public.shopsphere_products
                           SET stock_quantity = stock_quantity - %s, updated_at = now()
                           WHERE id = %s AND stock_quantity >= %s
                           RETURNING stock_quantity""",
                        (quantity, product_id, quantity),
                    )
                    if cursor.fetchone() is None:
                        raise OrderRejected(f"Insufficient stock for {product['name']}")
                    cursor.execute(
                        """INSERT INTO public.shopsphere_inventory_reservations
                           (order_id, product_id, quantity, expires_at)
                           VALUES (%s, %s, %s, %s)""",
                        (order["id"], product_id, quantity, order["reservation_expires_at"]),
                    )
                cursor.execute(ORDER_JSON_SQL + " WHERE o.user_id = %s AND o.id = %s", (user_id, order["id"]))
                created = cursor.fetchone()
                if created is None:
                    raise DatabaseUnavailable("new order could not be reloaded")
                return CheckoutResult(order=created["order_data"], replayed=False)
    except OrderRejected:
        raise
    except IdempotencyConflict:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("order could not be created") from exc


def list_customer_orders(database_url: str | None, connect_timeout: int, user_id: UUID) -> list[dict[str, Any]]:
    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(ORDER_JSON_SQL + " WHERE o.user_id = %s ORDER BY o.created_at DESC", (user_id,))
                return [row["order_data"] for row in cursor.fetchall()]
    except Exception as exc:
        raise DatabaseUnavailable("orders could not be loaded") from exc


def get_customer_order(database_url: str | None, connect_timeout: int, user_id: UUID, order_id: UUID) -> dict[str, Any]:
    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(ORDER_JSON_SQL + " WHERE o.user_id = %s AND o.id = %s", (user_id, order_id))
                row = cursor.fetchone()
                if row is None:
                    raise OrderNotFound("order not found")
                return row["order_data"]
    except OrderNotFound:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("order could not be loaded") from exc


def _release_order_reservations(cursor: Any, order_id: UUID) -> int:
    """Restock active lines once; the state transition is the idempotency guard."""

    cursor.execute(
        """SELECT product_id, quantity
           FROM public.shopsphere_inventory_reservations
           WHERE order_id = %s AND reservation_status = 'reserved'
           ORDER BY product_id FOR UPDATE""",
        (order_id,),
    )
    reservations = cursor.fetchall()
    for reservation in reservations:
        cursor.execute(
            """UPDATE public.shopsphere_products
               SET stock_quantity = stock_quantity + %s, updated_at = now()
               WHERE id = %s RETURNING stock_quantity""",
            (reservation["quantity"], reservation["product_id"]),
        )
        if cursor.fetchone() is None:
            raise DatabaseUnavailable("reserved product is missing")
    if reservations:
        cursor.execute(
            """UPDATE public.shopsphere_inventory_reservations
               SET reservation_status = 'released', released_at = now()
               WHERE order_id = %s AND reservation_status = 'reserved'""",
            (order_id,),
        )
    return len(reservations)


def release_expired_reservations(
    database_url: str | None,
    connect_timeout: int,
    batch_size: int = 100,
) -> int:
    """Cancel expired pending orders and restore their reserved stock atomically."""

    from psycopg.rows import dict_row

    if batch_size < 1 or batch_size > 1000:
        raise ValueError("batch_size must be between 1 and 1000")
    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """SELECT o.id
                       FROM public.shopsphere_orders AS o
                       WHERE o.status = 'pending'
                         AND o.simulated_payment_status = 'pending'
                         AND o.reservation_expires_at <= now()
                         AND EXISTS (
                           SELECT 1 FROM public.shopsphere_inventory_reservations AS r
                           WHERE r.order_id = o.id AND r.reservation_status = 'reserved'
                         )
                       ORDER BY o.reservation_expires_at, o.id
                       LIMIT %s FOR UPDATE OF o SKIP LOCKED""",
                    (batch_size,),
                )
                expired_orders = cursor.fetchall()
                for order in expired_orders:
                    _release_order_reservations(cursor, order["id"])
                    cursor.execute(
                        """UPDATE public.shopsphere_orders
                           SET status = 'cancelled', updated_at = now()
                           WHERE id = %s AND status = 'pending'""",
                        (order["id"],),
                    )
                return len(expired_orders)
    except Exception as exc:
        raise DatabaseUnavailable("expired reservations could not be released") from exc


def _require_admin(cursor: Any, user_id: UUID) -> None:
    cursor.execute("SELECT role FROM public.shopsphere_roles WHERE user_id = %s FOR SHARE", (user_id,))
    row = cursor.fetchone()
    if row is None or row["role"] != "admin":
        raise AdminForbidden("admin role required")


def list_all_orders(database_url: str | None, connect_timeout: int, admin_user_id: UUID) -> list[dict[str, Any]]:
    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                _require_admin(cursor, admin_user_id)
                cursor.execute(ORDER_JSON_SQL + " ORDER BY o.created_at DESC")
                return [row["order_data"] for row in cursor.fetchall()]
    except AdminForbidden:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("orders could not be loaded") from exc


_STATUS_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def update_order_status(
    database_url: str | None,
    connect_timeout: int,
    admin_user_id: UUID,
    order_id: UUID,
    new_status: str,
) -> dict[str, Any]:
    from psycopg.rows import dict_row

    try:
        with _connect(database_url, connect_timeout) as connection, connection.cursor(row_factory=dict_row) as cursor:
                _require_admin(cursor, admin_user_id)
                cursor.execute("SELECT status FROM public.shopsphere_orders WHERE id = %s FOR UPDATE", (order_id,))
                row = cursor.fetchone()
                if row is None:
                    raise OrderNotFound("order not found")
                if new_status not in _STATUS_TRANSITIONS[row["status"]]:
                    raise OrderRejected("Order status transition is not allowed")
                if new_status == "cancelled":
                    _release_order_reservations(cursor, order_id)
                elif new_status == "shipped":
                    cursor.execute(
                        """UPDATE public.shopsphere_inventory_reservations
                           SET reservation_status = 'fulfilled', fulfilled_at = now()
                           WHERE order_id = %s AND reservation_status = 'reserved'""",
                        (order_id,),
                    )
                cursor.execute(
                    """UPDATE public.shopsphere_orders SET status = %s, updated_at = now()
                       WHERE id = %s RETURNING id, status, updated_at""",
                    (new_status, order_id),
                )
                return cursor.fetchone()
    except (AdminForbidden, OrderNotFound, OrderRejected):
        raise
    except Exception as exc:
        raise DatabaseUnavailable("order status could not be updated") from exc
