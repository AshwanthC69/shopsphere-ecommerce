"""Settings validation tests that run with Python's standard library."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config import (
    BACKEND_ENV_FILE,
    ConfigurationError,
    Settings,
    load_backend_environment,
)


class SettingsTests(unittest.TestCase):
    def test_database_url_may_be_unset_for_local_health_reporting(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_environment()
        self.assertIsNone(settings.database_url)
        self.assertEqual(settings.database_connect_timeout, 3)

    def test_settings_loads_exact_project_env_file_without_override(self) -> None:
        with patch("app.config.load_dotenv") as dotenv_loader:
            load_backend_environment()
        dotenv_loader.assert_called_once_with(dotenv_path=BACKEND_ENV_FILE, override=False)
        self.assertEqual(
            BACKEND_ENV_FILE,
            Path(__file__).resolve().parents[1] / ".env",
        )

    def test_backend_env_file_supplies_database_url_when_present(self) -> None:
        if not BACKEND_ENV_FILE.is_file():
            self.skipTest("backend/.env is not present in this checkout")
        with patch.dict(os.environ, {}, clear=True):
            load_backend_environment()
            self.assertTrue(os.getenv("DATABASE_URL"))

    def test_backend_env_does_not_override_process_database_url(self) -> None:
        process_database_url = "postgresql://process.invalid/shop"
        with patch.dict(os.environ, {"DATABASE_URL": process_database_url}, clear=True):
            load_backend_environment()
            self.assertEqual(os.getenv("DATABASE_URL"), process_database_url)

    def test_accepts_postgresql_url(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@db.example.test:5432/shop"}, clear=True):
            settings = Settings.from_environment()
        self.assertEqual(settings.database_url, "postgresql://user:pass@db.example.test:5432/shop")

    def test_rejects_non_postgresql_url_without_echoing_it(self) -> None:
        secretish_value = "https://user:secret@example.test"
        with patch.dict(os.environ, {"DATABASE_URL": secretish_value}, clear=True), self.assertRaises(ConfigurationError) as caught:
            Settings.from_environment()
        self.assertNotIn("secret", str(caught.exception))

    def test_rejects_unknown_environment(self) -> None:
        with patch.dict(os.environ, {"APP_ENV": "prod-ish"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_rejects_invalid_connection_timeout(self) -> None:
        with patch.dict(os.environ, {"DATABASE_CONNECT_TIMEOUT": "0"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_accepts_supabase_auth_configuration(self) -> None:
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://project.example.test/",
            "SUPABASE_ANON_KEY": "public-key",
        }, clear=True):
            settings = Settings.from_environment()
        self.assertEqual(settings.supabase_url, "https://project.example.test")
        self.assertEqual(settings.supabase_anon_key, "public-key")

    def test_rejects_partial_supabase_auth_configuration(self) -> None:
        with patch.dict(os.environ, {"SUPABASE_URL": "https://project.example.test"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_rejects_http_supabase_url_in_production(self) -> None:
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "SUPABASE_URL": "http://project.example.test",
            "SUPABASE_ANON_KEY": "public-key",
            "FRONTEND_ORIGIN": "https://shop.example.test",
        }, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_production_requires_database_with_ssl_and_auth_settings(self) -> None:
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_production_rejects_database_without_encryption(self) -> None:
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql://backend:secret@db.example.test/shop",
            "SUPABASE_URL": "https://auth.example.test",
            "SUPABASE_ANON_KEY": "public-key",
            "FRONTEND_ORIGIN": "https://shop.example.test",
        }, clear=True), self.assertRaises(ConfigurationError) as caught:
            Settings.from_environment()
        self.assertNotIn("secret", str(caught.exception))

    def test_production_accepts_tls_database_and_https_auth(self) -> None:
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql://backend:secret@db.example.test/shop?sslmode=verify-full",
            "SUPABASE_URL": "https://auth.example.test",
            "SUPABASE_ANON_KEY": "public-key",
            "FRONTEND_ORIGIN": "https://shop.example.test",
        }, clear=True):
            settings = Settings.from_environment()
        self.assertEqual(settings.environment, "production")

    def test_frontend_origin_must_be_an_origin_without_path(self) -> None:
        with patch.dict(os.environ, {"FRONTEND_ORIGIN": "https://shop.example.test/store"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()

    def test_reservation_duration_is_bounded(self) -> None:
        with patch.dict(os.environ, {"ORDER_RESERVATION_SECONDS": "30"}, clear=True), self.assertRaises(ConfigurationError):
            Settings.from_environment()


if __name__ == "__main__":
    unittest.main()
