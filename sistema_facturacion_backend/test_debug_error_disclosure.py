"""Error responses must not disclose the server layout or database settings.

These tests exercise the WSGI and ASGI entry points. They fail while the
settings module those entry points load keeps debug mode on: a disallowed
Host header returns Django's technical error page, and a failed database
connection on an API request includes connection parameters in that page.
They pass once those responses are generic and no longer contain that
information.
"""

import asyncio
import copy
import io
import os
import unittest

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", "sistema_facturacion_backend.settings"
)

import sistema_facturacion_backend.settings as configured_settings
from django.db import connections
from django.test.utils import override_settings

from sistema_facturacion_backend.asgi import application as asgi_application
from sistema_facturacion_backend.wsgi import application as wsgi_application

# Snapshotted at import so a test runner cannot swap these out before the
# assertions. The password is read from the settings module at runtime and is
# never written into this file.
_DATABASES = copy.deepcopy(configured_settings.DATABASES)
_DEBUG = configured_settings.DEBUG
_ALLOWED_HOSTS = list(configured_settings.ALLOWED_HOSTS)
_BASE_DIR = str(configured_settings.BASE_DIR)

_DISALLOWED_HOST = "attacker.example"
_API_PATHS = (
    "/api/usuarios-sistema/",
    "/api/categorias/",
    "/api/productos/",
    "/api/clientes/",
    "/api/proveedores/",
    "/api/facturas/",
    "/api/detalle-facturas/",
    "/api/compras/",
    "/api/detalle-compras/",
)


def _reset_database_connections():
    """Drop cached wrappers so DATABASES overrides apply to the next request.

    ConnectionHandler keeps the settings it first read, and close_all() only
    closes the socket. Without this, a request still uses the original
    database settings.
    """
    connections.close_all()
    connections._settings = None
    connections.__dict__.pop("settings", None)
    local = connections._connections
    for alias in ("default",):
        if hasattr(local, alias):
            delattr(local, alias)


def _disclosure_markers():
    database = _DATABASES["default"]
    return (
        ("database name", database["NAME"]),
        ("database user", database["USER"]),
        ("database host", database["HOST"]),
        ("database port", str(database["PORT"])),
        ("database password", database["PASSWORD"]),
        ("project base path", _BASE_DIR),
        ("installed application", "usuarios_sistema"),
        ("debug error page", "DEBUG = True"),
    )


def _call_wsgi(path, host, accept):
    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = headers

    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(b""),
        "wsgi.errors": io.StringIO(),
        "wsgi.multithread": False,
        "wsgi.multiprocess": False,
        "wsgi.run_once": False,
        "CONTENT_TYPE": "text/plain",
        "CONTENT_LENGTH": "0",
        "HTTP_HOST": host,
        "HTTP_ACCEPT": accept,
    }
    result = wsgi_application(environ, start_response)
    try:
        body = b"".join(result)
    finally:
        close = getattr(result, "close", None)
        if close is not None:
            close()
    status_code = int(captured["status"].split()[0])
    return status_code, body


def _call_asgi(path, host, accept):
    async def run():
        sent = []
        finished = asyncio.Event()
        phase = {"request_sent": False}

        async def receive():
            if not phase["request_sent"]:
                phase["request_sent"] = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await finished.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)
            if message["type"] == "http.response.body" and not message.get(
                "more_body", False
            ):
                finished.set()

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": [
                (b"host", host.encode("ascii")),
                (b"accept", accept.encode("ascii")),
            ],
            "client": ("203.0.113.10", 443),
            "server": ("127.0.0.1", 80),
        }
        await asyncio.wait_for(
            asgi_application(scope, receive, send),
            timeout=15,
        )
        status = next(
            message["status"]
            for message in sent
            if message["type"] == "http.response.start"
        )
        body = b"".join(
            message.get("body", b"")
            for message in sent
            if message["type"] == "http.response.body"
        )
        return status, body

    return asyncio.run(run())


class DebugErrorDisclosureTests(unittest.TestCase):
    def assert_no_disclosure(self, body):
        text = body.decode("utf-8", errors="replace")
        disclosed = [
            label for label, value in _disclosure_markers() if value and value in text
        ]
        if disclosed:
            self.fail(
                "error response disclosed: " + ", ".join(disclosed)
            )

    def setUp(self):
        password = _DATABASES["default"]["PASSWORD"]
        self.assertTrue(password, "database password setting is empty")
        for label, value in _disclosure_markers():
            if label == "database password":
                continue
            if value and password != value and password in value:
                self.fail(
                    "database password is embedded in another marker "
                    "and cannot be checked on its own"
                )

    def _unreachable_databases(self):
        databases = copy.deepcopy(_DATABASES)
        default = databases["default"]
        default["HOST"] = "127.0.0.1"
        default["PORT"] = "1"
        options = dict(default.get("OPTIONS") or {})
        options["connect_timeout"] = 1
        default["OPTIONS"] = options
        return databases

    def _allowed_local_hosts(self):
        allowed = list(_ALLOWED_HOSTS)
        if "*" not in allowed and "localhost" not in allowed:
            allowed.append("localhost")
        return allowed

    def test_disallowed_host_wsgi_html_hides_settings(self):
        paths = ("/", "/admin/", *_API_PATHS)
        with override_settings(DEBUG=_DEBUG, ALLOWED_HOSTS=list(_ALLOWED_HOSTS)):
            _reset_database_connections()
            try:
                for path in paths:
                    with self.subTest(path=path, accept="text/html"):
                        status, body = _call_wsgi(
                            path, _DISALLOWED_HOST, "text/html"
                        )
                        self.assertEqual(status, 400)
                        self.assert_no_disclosure(body)
                    with self.subTest(path=path, accept="application/json"):
                        status, body = _call_wsgi(
                            path, _DISALLOWED_HOST, "application/json"
                        )
                        self.assertEqual(status, 400)
                        self.assert_no_disclosure(body)
            finally:
                _reset_database_connections()

    def test_disallowed_host_asgi_html_hides_settings(self):
        with override_settings(DEBUG=_DEBUG, ALLOWED_HOSTS=list(_ALLOWED_HOSTS)):
            _reset_database_connections()
            try:
                for path in ("/", "/api/clientes/"):
                    with self.subTest(path=path):
                        status, body = _call_asgi(
                            path, _DISALLOWED_HOST, "text/html"
                        )
                        self.assertEqual(status, 400)
                        self.assert_no_disclosure(body)
            finally:
                _reset_database_connections()

    def test_database_connection_error_wsgi_hides_connection_parameters(self):
        with override_settings(
            DEBUG=_DEBUG,
            ALLOWED_HOSTS=self._allowed_local_hosts(),
            DATABASES=self._unreachable_databases(),
        ):
            _reset_database_connections()
            try:
                for path in _API_PATHS:
                    for accept in ("text/html", "application/json"):
                        with self.subTest(path=path, accept=accept):
                            status, body = _call_wsgi(path, "localhost", accept)
                            self.assertEqual(status, 500)
                            self.assert_no_disclosure(body)
            finally:
                _reset_database_connections()

    def test_database_connection_error_asgi_hides_connection_parameters(self):
        with override_settings(
            DEBUG=_DEBUG,
            ALLOWED_HOSTS=self._allowed_local_hosts(),
            DATABASES=self._unreachable_databases(),
        ):
            _reset_database_connections()
            try:
                status, body = _call_asgi(
                    "/api/clientes/", "localhost", "text/html"
                )
                self.assertEqual(status, 500)
                self.assert_no_disclosure(body)
            finally:
                _reset_database_connections()


if __name__ == "__main__":
    unittest.main()
