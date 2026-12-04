"""The WSGI settings module must not ship a database password or signing key.

These tests fail while sistema_facturacion_backend/settings.py still assigns
those values as literals. They pass once the process that wsgi.py starts takes
DJANGO_SECRET_KEY and POSTGRES_PASSWORD from the environment and refuses to
start when either variable is missing.

Run:
    python3 -m unittest tests.test_settings_secrets
"""

import ast
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS_MODULE = "sistema_facturacion_backend.settings"
SETTINGS_PATH = ROOT / "sistema_facturacion_backend" / "settings.py"

# Operator-supplied placeholders. They are not values from the repository.
OPERATOR_SIGNING_KEY = "operator-supplied-signing-key"
OPERATOR_DB_PASSWORD = "operator-supplied-db-password"

ALLOWED_SECRET_KEY_STRINGS = frozenset({"DJANGO_SECRET_KEY", "SECRET_KEY"})
ALLOWED_PASSWORD_STRINGS = frozenset(
    {"POSTGRES_PASSWORD", "PASSWORD", "DB_PASSWORD"}
)


def _string_constants(node):
    return [
        child.value
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    ]


def _assigned_value(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return node.value
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == name
        ):
            return node.value
    raise AssertionError(f"{name} is not assigned in the settings module")


def _dict_value(dict_node, key):
    for key_node, value_node in zip(dict_node.keys, dict_node.values):
        if isinstance(key_node, ast.Constant) and key_node.value == key:
            return value_node
    return None


def database_password_expression(tree):
    databases = _assigned_value(tree, "DATABASES")
    if not isinstance(databases, ast.Dict):
        raise AssertionError("DATABASES must be a dict literal so its password source can be checked")
    default = _dict_value(databases, "default")
    if not isinstance(default, ast.Dict):
        raise AssertionError("DATABASES['default'] must be a dict literal")
    password = _dict_value(default, "PASSWORD")
    if password is None:
        raise AssertionError("DATABASES['default']['PASSWORD'] is missing")
    return password


def settings_module_from(path):
    tree = ast.parse(path.read_text())
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (
            isinstance(func, ast.Attribute)
            and func.attr == "setdefault"
            and len(node.args) == 2
        ):
            continue
        variable, value = node.args
        if (
            isinstance(variable, ast.Constant)
            and variable.value == "DJANGO_SETTINGS_MODULE"
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        ):
            found.append(value.value)
    return found


class SettingsSecretTests(unittest.TestCase):
    def test_entrypoints_load_one_settings_module(self):
        entrypoints = [
            ROOT / "sistema_facturacion_backend" / "wsgi.py",
            ROOT / "sistema_facturacion_backend" / "asgi.py",
            ROOT / "manage.py",
        ]
        modules = []
        for path in entrypoints:
            found = settings_module_from(path)
            self.assertEqual(
                found,
                [SETTINGS_MODULE],
                f"{path.relative_to(ROOT)} must load {SETTINGS_MODULE}",
            )
            modules.extend(found)
        self.assertEqual(set(modules), {SETTINGS_MODULE})

    def test_settings_source_has_no_literal_signing_key_or_db_password(self):
        tree = ast.parse(SETTINGS_PATH.read_text())
        secret_strings = set(_string_constants(_assigned_value(tree, "SECRET_KEY")))
        password_strings = set(_string_constants(database_password_expression(tree)))
        with self.subTest("signing key"):
            self.assertEqual(
                len(secret_strings - ALLOWED_SECRET_KEY_STRINGS),
                0,
                "SECRET_KEY must be read from DJANGO_SECRET_KEY, not assigned a literal",
            )
        with self.subTest("database password"):
            self.assertEqual(
                len(password_strings - ALLOWED_PASSWORD_STRINGS),
                0,
                "DATABASES default PASSWORD must be read from POSTGRES_PASSWORD, not assigned a literal",
            )

    def test_wsgi_uses_environment_secrets_and_rejects_repo_literals(self):
        report = _run_worker("with-env")
        expectations = {
            "wsgi_loaded": "WSGI application did not load the settings module",
            "secret_matches_env": "SECRET_KEY used by Django signing did not follow DJANGO_SECRET_KEY",
            "password_matches_env": "Database PASSWORD did not follow POSTGRES_PASSWORD",
            "conn_password_matches_env": "PostgreSQL connection parameters did not use POSTGRES_PASSWORD",
            "literals_cannot_forge_signing": "A string literal in settings.py produced a signature Django accepted",
            "literals_cannot_forge_session": "A string literal in settings.py forged a database-session payload the app accepts",
            "literals_cannot_forge_message_cookie": "A string literal in settings.py forged a signed messages cookie the app accepts",
        }
        for key, message in expectations.items():
            with self.subTest(key):
                self.assertTrue(report[key], message)

    def test_wsgi_refuses_to_start_without_environment_secrets(self):
        report = _run_worker("without-env")
        with self.subTest("startup"):
            self.assertTrue(
                report["startup_failed"],
                "WSGI started with a signing key and database password that were not supplied in the environment",
            )
        with self.subTest("signing key"):
            self.assertFalse(
                report["loaded_literal_secret"],
                "Without DJANGO_SECRET_KEY, the process still loaded a signing key that is written in the source",
            )
        with self.subTest("database password"):
            self.assertFalse(
                report["loaded_literal_password"],
                "Without POSTGRES_PASSWORD, the process still loaded a database password that is written in the source",
            )


def _run_worker(mode):
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = SETTINGS_MODULE
    env.pop("DJANGO_SECRET_KEY", None)
    env.pop("POSTGRES_PASSWORD", None)
    if mode == "with-env":
        env["DJANGO_SECRET_KEY"] = OPERATOR_SIGNING_KEY
        env["POSTGRES_PASSWORD"] = OPERATOR_DB_PASSWORD
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker", mode],
        cwd=ROOT,
        env={**env, "PYTHONPATH": str(ROOT)},
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0 and not completed.stdout.strip().startswith("{"):
        raise AssertionError(
            "secret check worker failed\n"
            f"exit={completed.returncode}\n"
            f"stderr={completed.stderr}"
        )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"secret check worker returned no report\nstderr={completed.stderr}"
        ) from exc


def _worker(mode):
    """Load the application the way wsgi.py does and report only booleans."""
    source = SETTINGS_PATH.read_text()
    literals = [
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value
    ]
    if mode == "without-env":
        report = {
            "startup_failed": False,
            "loaded_literal_secret": False,
            "loaded_literal_password": False,
        }
        try:
            from django.core.wsgi import get_wsgi_application

            get_wsgi_application()
            from django.conf import settings

            secret = settings.SECRET_KEY
            password = settings.DATABASES["default"]["PASSWORD"]
            report["loaded_literal_secret"] = secret in literals
            report["loaded_literal_password"] = password in literals
        except Exception:
            report["startup_failed"] = True
        print(json.dumps(report))
        return

    from django.core.wsgi import get_wsgi_application

    application = get_wsgi_application()
    from django.conf import settings
    from django.contrib.messages.storage.base import Message
    from django.contrib.messages.storage.cookie import (
        CookieStorage,
        MessagePartGatherSerializer,
        MessagePartSerializer,
    )
    from django.contrib.sessions.backends.db import SessionStore
    from django.core import signing
    from django.core.signing import TimestampSigner
    from django.db.backends.postgresql.base import DatabaseWrapper

    del application
    secret = settings.SECRET_KEY
    password = settings.DATABASES["default"]["PASSWORD"]
    params = DatabaseWrapper(settings.DATABASES["default"]).get_connection_params()
    store = SessionStore()
    messages = CookieStorage(None)
    payload = "billing-session"
    session_data = {"_auth_user_id": "1"}

    def literal_forges_signing(key):
        try:
            return signing.loads(signing.dumps(payload, key=key)) == payload
        except signing.BadSignature:
            return False

    def literal_forges_session(key):
        encoded = signing.dumps(
            session_data,
            key=key,
            salt=store.key_salt,
            serializer=store.serializer,
            compress=True,
        )
        return store.decode(encoded).get("_auth_user_id") == "1"

    serialized_messages = MessagePartSerializer().dumps([Message(20, "notice")])
    own_cookie = messages._encode([Message(20, "notice")])
    if messages._decode(own_cookie) is None:
        raise RuntimeError("the application rejected its own messages cookie")

    def literal_forges_message(key):
        attacker = TimestampSigner(
            key=signing._cookie_signer_key(key),
            salt=messages.key_salt,
        )
        token = attacker.sign_object(
            serialized_messages,
            serializer=MessagePartGatherSerializer,
            compress=True,
        )
        try:
            return messages._decode(token) is not None
        except (signing.BadSignature, ValueError):
            return False

    report = {
        "wsgi_loaded": True,
        "secret_matches_env": secret == os.environ.get("DJANGO_SECRET_KEY"),
        "password_matches_env": password == os.environ.get("POSTGRES_PASSWORD"),
        "conn_password_matches_env": params.get("password")
        == os.environ.get("POSTGRES_PASSWORD"),
        "literals_cannot_forge_signing": not any(
            literal_forges_signing(item) for item in literals
        ),
        "literals_cannot_forge_session": not any(
            literal_forges_session(item) for item in literals
        ),
        "literals_cannot_forge_message_cookie": not any(
            literal_forges_message(item) for item in literals
        ),
    }
    print(json.dumps(report))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--worker":
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", SETTINGS_MODULE)
        sys.path.insert(0, str(ROOT))
        import logging

        logging.disable(logging.CRITICAL)
        _worker(sys.argv[2])
    else:
        unittest.main()
