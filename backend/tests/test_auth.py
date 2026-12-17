"""Supabase Auth token verification tests."""

from __future__ import annotations

import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from app.auth import AuthServiceUnavailable, InvalidAccessToken, verify_access_token
from app.config import Settings


class Response:
    def __init__(self, data: bytes):
        self.data = io.BytesIO(data)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.data.read()


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(supabase_url="https://project.example.test", supabase_anon_key="public-key")

    def test_auth_user_endpoint_validates_access_token_and_returns_user_id(self):
        with patch("app.auth.urlopen", return_value=Response(b'{"id":"ad23681e-d339-49fc-94be-09513edcedf0"}')) as open_url:
            principal = verify_access_token("opaque-access-token", self.settings)
        self.assertEqual(str(principal.user_id), "ad23681e-d339-49fc-94be-09513edcedf0")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://project.example.test/auth/v1/user")
        self.assertEqual(request.get_header("Authorization"), "Bearer opaque-access-token")
        self.assertEqual(request.get_header("Apikey"), "public-key")

    def test_auth_rejects_invalid_token(self):
        error = HTTPError("https://project.example.test/auth/v1/user", 401, "Unauthorized", {}, None)
        with patch("app.auth.urlopen", side_effect=error), self.assertRaises(InvalidAccessToken):
            verify_access_token("invalid", self.settings)

    def test_auth_http_failure_logs_only_status_code(self):
        error = HTTPError("https://project.example.test/auth/v1/user", 500, "upstream secret detail", {}, None)
        with patch("app.auth.urlopen", side_effect=error), self.assertLogs("app.auth", level="WARNING") as logs, \
             self.assertRaises(AuthServiceUnavailable) as caught:
            verify_access_token("sensitive-access-token", self.settings)
        self.assertNotIn("secret", str(caught.exception))
        self.assertIn("HTTP status 500", " ".join(logs.output))
        self.assertNotIn("sensitive-access-token", " ".join(logs.output))
        self.assertNotIn("upstream secret detail", " ".join(logs.output))

    def test_invalid_token_http_status_still_raises_invalid_access_token(self):
        error = HTTPError("https://project.example.test/auth/v1/user", 401, "Unauthorized", {}, None)
        with patch("app.auth.urlopen", side_effect=error), self.assertLogs("app.auth", level="WARNING") as logs, \
             self.assertRaises(InvalidAccessToken):
            verify_access_token("sensitive-access-token", self.settings)
        self.assertIn("HTTP status 401", " ".join(logs.output))
        self.assertNotIn("sensitive-access-token", " ".join(logs.output))

    def test_url_error_logs_safe_network_diagnostics_without_reason_text(self):
        error = URLError(OSError(111, "Connection refused; credential=secret"))
        with patch("app.auth.urlopen", side_effect=error), self.assertLogs("app.auth", level="WARNING") as logs, \
             self.assertRaises(AuthServiceUnavailable):
            verify_access_token("sensitive-access-token", self.settings)
        output = " ".join(logs.output)
        self.assertIn("error_type=ConnectionRefusedError", output)
        self.assertIn("errno=111", output)
        self.assertIn("ECONNREFUSED", output)
        self.assertNotIn("credential", output)
        self.assertNotIn("secret", output)
        self.assertNotIn("sensitive-access-token", output)

    def test_timeout_logs_safe_diagnostics_without_exception_text(self):
        with patch("app.auth.urlopen", side_effect=TimeoutError("token=secret")), \
             self.assertLogs("app.auth", level="WARNING") as logs, \
             self.assertRaises(AuthServiceUnavailable):
            verify_access_token("sensitive-access-token", self.settings)
        output = " ".join(logs.output)
        self.assertIn("error_type=TimeoutError", output)
        self.assertNotIn("token=secret", output)
        self.assertNotIn("sensitive-access-token", output)


if __name__ == "__main__":
    unittest.main()
