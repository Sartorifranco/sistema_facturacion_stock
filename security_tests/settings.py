"""Test settings. Point the suite at a local SQLite database so it does not
open the database configured for the application.
"""

from sistema_facturacion_backend.settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# The test client calls the API as 127.0.0.1. The shipped settings allow that
# host only while DEBUG is on, and the test runner turns DEBUG off, so name
# the host here. This does not grant any permission on the views.
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
