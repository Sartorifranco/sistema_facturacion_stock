"""Settings used only by the credential-storage tests.

The project settings point at PostgreSQL. These tests swap in SQLite so the
same model, serializer, and admin save path can run without that server.
"""

import tempfile
from pathlib import Path

from sistema_facturacion_backend.settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(Path(tempfile.gettempdir()) / "usuarios_sistema_credential_tests.sqlite3"),
    }
}
