"""Test settings. Uses the project settings and an in-memory database.

The product settings name a PostgreSQL database. These tests exercise the
HTTP views, so the engine can be SQLite. Nothing here changes production
settings.
"""

from sistema_facturacion_backend.settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
