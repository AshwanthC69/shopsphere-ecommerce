"""One-shot command for a trusted scheduler to release expired stock holds."""

from __future__ import annotations

import argparse
import logging
import sys

from app.config import ConfigurationError, Settings
from app.db import DatabaseUnavailable, release_expired_reservations

logger = logging.getLogger(__name__)
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    try:
        settings = Settings.from_environment()
        if not settings.database_url:
            raise ConfigurationError("DATABASE_URL is required for reservation expiry")
        released = release_expired_reservations(
            settings.database_url, settings.database_connect_timeout, args.batch_size
        )
    except (ConfigurationError, DatabaseUnavailable, ValueError):
        logger.error("Expired reservation processing failed")
        return 1
    print(released)
    return 0


if __name__ == "__main__":
    sys.exit(main())
