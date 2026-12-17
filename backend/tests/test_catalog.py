"""Public catalog API tests; database calls are mocked."""

from __future__ import annotations

import asyncio
import os
import unittest
from unittest.mock import patch
from uuid import UUID

import httpx
from fastapi.middleware.cors import CORSMiddleware
from app.db import DatabaseUnavailable
from app.main import app

PRODUCT_ID = UUID("b1021c7d-b92c-4b59-a6cf-2d0801b08b4d")
CATEGORY_ID = UUID("a46bf7ee-5818-4e1b-83ad-0c3ee88806da")


async def run_inline(function, *args, **kwargs):
    return function(*args, **kwargs)


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


class PublicCatalogApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(
            os.environ,
            {"DATABASE_URL": "postgresql://backend:test@db.invalid/shop"},
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.offload = patch("app.main.asyncio.to_thread", side_effect=run_inline)
        self.offload.start()
        self.addCleanup(self.offload.stop)

    @staticmethod
    def product_row() -> dict:
        return {
            "id": PRODUCT_ID,
            "name": "Arc Desk Lamp",
            "description": "Warm, focused light for work and reading.",
            "price_paise": 229900,
            "image_path": "/images/products/arc-desk-lamp.png",
            "rating": 4.7,
            "is_featured": True,
            "stock_available": False,
            "category_id": CATEGORY_ID,
            "category_name": "Home & Living",
            "category_slug": "home-living",
        }

    def test_catalog_returns_products_with_schema_backed_category_and_stock(self) -> None:
        page = {"items": [self.product_row()], "total": 1, "limit": 24, "offset": 0}
        with patch("app.main.list_public_products", return_value=page) as list_products:
            response = request("GET", "/api/products")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["items"][0], {
            "id": str(PRODUCT_ID),
            "name": "Arc Desk Lamp",
            "description": "Warm, focused light for work and reading.",
            "price_paise": 229900,
            "image_path": "/images/products/arc-desk-lamp.png",
            "rating": 4.7,
            "is_featured": True,
            "stock_available": False,
            "category": {
                "id": str(CATEGORY_ID),
                "name": "Home & Living",
                "slug": "home-living",
            },
        })
        self.assertEqual(list_products.call_args.args[2:], (None, None, "featured", 24, 0))

    def test_catalog_passes_search_category_sort_and_page_to_database(self) -> None:
        page = {"items": [], "total": 11, "limit": 5, "offset": 10}
        with patch("app.main.list_public_products", return_value=page) as list_products:
            response = request(
                "GET",
                "/api/products?search=desk&category=home-living&sort=price_asc&limit=5&offset=10",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list_products.call_args.args[2:], ("desk", "home-living", "price_asc", 5, 10))

    def test_catalog_rejects_invalid_query_parameters_before_database_access(self) -> None:
        invalid_queries = (
            "?limit=0",
            "?offset=-1",
            "?sort=arbitrary-sql",
            "?category=Home%20Living",
            f"?search={'x' * 101}",
        )
        with patch("app.main.list_public_products") as list_products:
            for query in invalid_queries:
                with self.subTest(query=query):
                    response = request("GET", f"/api/products{query}")
                    self.assertEqual(response.status_code, 422)
        list_products.assert_not_called()

    def test_database_failure_returns_generic_catalog_error(self) -> None:
        with patch("app.main.list_public_products", side_effect=DatabaseUnavailable("private db details")):
            response = request("GET", "/api/products")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Catalog is temporarily unavailable"})
        self.assertNotIn("private db details", response.text)

    def test_cors_allows_configured_frontend_and_rejects_other_origins(self) -> None:
        configured_origin = next(
            middleware.kwargs["allow_origins"][0]
            for middleware in app.user_middleware
            if middleware.cls is CORSMiddleware
        )

        with patch(
            "app.main.list_public_products",
            return_value={
                "items": [],
                "total": 0,
                "limit": 24,
                "offset": 0,
            },
        ):
            allowed = request(
                "GET",
                "/api/products",
                headers={"Origin": configured_origin},
            )
            rejected = request(
                "GET",
                "/api/products",
                headers={"Origin": "https://untrusted.example"},
            )

        self.assertEqual(
            allowed.headers["access-control-allow-origin"],
            configured_origin,
        )
        self.assertNotIn(
            "access-control-allow-origin",
            rejected.headers,
        )
