"""HTTP tests for process and PostgreSQL health endpoints."""

from __future__ import annotations

import asyncio
import os
import unittest
from unittest.mock import patch

try:
    import httpx
    from app.main import app
    FASTAPI_AVAILABLE = True
except ImportError:
    httpx = None  # type: ignore[assignment]
    app = None  # type: ignore[assignment]
    FASTAPI_AVAILABLE = False


async def run_inline(function, *args, **kwargs):
    """The local Python thread-pool implementation hangs; keep unit work inline."""
    return function(*args, **kwargs)


@unittest.skipUnless(FASTAPI_AVAILABLE, "FastAPI and its HTTP test dependencies are not installed")
class HealthEndpointTests(unittest.TestCase):
    def request(self, path: str):
        async def send():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.get(path)
        with patch("app.main.asyncio.to_thread", side_effect=run_inline):
            return asyncio.run(send())

    def test_liveness_does_not_depend_on_database_configuration(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            response = self.request("/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "alive"})

    def test_database_health_reports_unconfigured_database(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            response = self.request("/health/database")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable", "database": "not_configured"})

    def test_readiness_is_not_ready_without_database_configuration(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            response = self.request("/health/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "not_ready", "database": "not_configured"})

    def test_database_health_returns_connected_only_after_successful_ping(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@db.example.test/shop"}, clear=True), \
             patch("app.main.check_database") as ping:
            response = self.request("/health/database")
        ping.assert_called_once()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "connected"})


if __name__ == "__main__":
    unittest.main()
