"""Verify Supabase access tokens through the Auth user endpoint."""

from __future__ import annotations

import errno
import json
import logging
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID

from app.config import Settings

logger = logging.getLogger(__name__)


class InvalidAccessToken(ValueError):
    """The caller did not provide a valid Supabase access token."""


class AuthServiceUnavailable(RuntimeError):
    """Supabase Auth could not be reached or returned an invalid response."""


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID


def _log_network_failure(error: URLError | TimeoutError) -> None:
    reason = error.reason if isinstance(error, URLError) else error
    reason_type = type(reason).__name__
    error_number = getattr(reason, "errno", None)
    error_code = errno.errorcode.get(error_number, "unknown") if isinstance(error_number, int) else "unknown"
    logger.warning(
        "Supabase Auth network request failed: error_type=%s errno=%s error_code=%s",
        reason_type,
        error_number if isinstance(error_number, int) else "unknown",
        error_code,
    )


def verify_access_token(token: str, settings: Settings) -> Principal:
    """Ask Supabase Auth to validate the bearer token; never trust client claims."""

    if not settings.supabase_url or not settings.supabase_anon_key:
        raise AuthServiceUnavailable("Supabase Auth is not configured")

    request = Request(
        f"{settings.supabase_url}/auth/v1/user",
        headers={"Authorization": f"Bearer {token}", "apikey": settings.supabase_anon_key},
        method="GET",
    )
    try:
        with urlopen(request, timeout=settings.auth_timeout_seconds) as response:
            payload = json.loads(response.read())
    except HTTPError as exc:
        logger.warning("Supabase Auth returned HTTP status %d", exc.code)
        exc.close()
        if exc.code in {401, 403}:
            raise InvalidAccessToken("invalid access token") from None
        raise AuthServiceUnavailable("Supabase Auth request failed") from None
    except URLError as exc:
        _log_network_failure(exc)
        raise AuthServiceUnavailable("Supabase Auth request failed") from None
    except TimeoutError as exc:
        _log_network_failure(exc)
        raise AuthServiceUnavailable("Supabase Auth request failed") from None
    except (OSError, json.JSONDecodeError):
        raise AuthServiceUnavailable("Supabase Auth request failed") from None

    try:
        user_id = UUID(str(payload["id"]))
    except (KeyError, TypeError, ValueError):
        raise AuthServiceUnavailable("Supabase Auth returned an invalid response") from None
    return Principal(user_id=user_id)
