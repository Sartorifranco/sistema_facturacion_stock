"""Settings used only to run the API tests without a PostgreSQL server.

The application views, serializers, and models are the ones in this project.
SQLite stores Producto.descripcion as unbounded text, same as the PostgreSQL
TextField the project migrates, so the request path under test is unchanged.
"""

from sistema_facturacion_backend.settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
