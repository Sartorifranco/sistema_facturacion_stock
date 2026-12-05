"""Spec for system-user credential storage.

These tests fail while a submitted credential is written unchanged into
usuarios_sistema.contraseña_hash. They pass once every write path stores a
Django password hash of that value and leaves an existing hash verifiable.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, identify_hasher
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from usuarios_sistema.models import UsuarioSistema

# Obvious placeholders. Not a credential used by this project.
PLACEHOLDER_SECRET = "placeholder-secret"
PLACEHOLDER_REPLACEMENT = "placeholder-secret-replaced"
PLACEHOLDER_OPERATOR = "placeholder-operator"


def stored_credential(nombre_usuario):
    """Read the credential column from the table, not from the in-memory instance."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT contraseña_hash FROM usuarios_sistema WHERE nombre_usuario = %s",
            [nombre_usuario],
        )
        row = cursor.fetchone()
    if row is None:
        raise AssertionError("no usuarios_sistema row for the submitted account name")
    return row[0]


def assert_stored_hash(test, stored, submitted):
    test.assertIsInstance(stored, str)
    test.assertFalse(
        stored == submitted,
        "credential column stored the submitted characters unchanged",
    )
    test.assertTrue(
        check_password(submitted, stored),
        "credential column is not a Django password hash of the submitted value",
    )
    identify_hasher(stored)


class CleartextCredentialStorageTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def _create_via_api(self, nombre_usuario, rol, secret=PLACEHOLDER_SECRET):
        response = self.client.post(
            "/api/usuarios-sistema/",
            {
                "nombre_usuario": nombre_usuario,
                "contraseña_hash": secret,
                "rol": rol,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("contraseña_hash", response.data)
        body = response.content.decode()
        self.assertNotIn(secret, body)
        return response

    def test_post_stores_hash_for_each_role(self):
        for rol in ("administrador", "vendedor", "repositor"):
            nombre = f"cuenta-{rol}"
            self._create_via_api(nombre, rol)
            assert_stored_hash(self, stored_credential(nombre), PLACEHOLDER_SECRET)

        listed = self.client.get("/api/usuarios-sistema/")
        self.assertEqual(listed.status_code, 200)
        self.assertNotIn(PLACEHOLDER_SECRET, listed.content.decode())
        for row in listed.data:
            self.assertNotIn("contraseña_hash", row)

    def test_put_replaces_credential_with_new_hash(self):
        created = self._create_via_api("cuenta-put", "vendedor")
        response = self.client.put(
            f"/api/usuarios-sistema/{created.data['id']}/",
            {
                "nombre_usuario": "cuenta-put",
                "contraseña_hash": PLACEHOLDER_REPLACEMENT,
                "rol": "administrador",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("contraseña_hash", response.data)
        self.assertNotIn(PLACEHOLDER_REPLACEMENT, response.content.decode())
        stored = stored_credential("cuenta-put")
        assert_stored_hash(self, stored, PLACEHOLDER_REPLACEMENT)
        self.assertFalse(
            check_password(PLACEHOLDER_SECRET, stored),
            "replaced credential still matches the previous submitted value",
        )

    def test_patch_replaces_credential_with_new_hash(self):
        created = self._create_via_api("cuenta-patch", "repositor")
        response = self.client.patch(
            f"/api/usuarios-sistema/{created.data['id']}/",
            {"contraseña_hash": PLACEHOLDER_REPLACEMENT},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("contraseña_hash", response.data)
        self.assertNotIn(PLACEHOLDER_REPLACEMENT, response.content.decode())
        stored = stored_credential("cuenta-patch")
        assert_stored_hash(self, stored, PLACEHOLDER_REPLACEMENT)
        self.assertFalse(
            check_password(PLACEHOLDER_SECRET, stored),
            "replaced credential still matches the previous submitted value",
        )

    def test_patch_without_credential_keeps_existing_hash(self):
        created = self._create_via_api("cuenta-parcial", "vendedor")
        before = stored_credential("cuenta-parcial")
        response = self.client.patch(
            f"/api/usuarios-sistema/{created.data['id']}/",
            {"rol": "administrador"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        stored = stored_credential("cuenta-parcial")
        self.assertEqual(stored, before)
        assert_stored_hash(self, stored, PLACEHOLDER_SECRET)
        self.assertEqual(
            UsuarioSistema.objects.get(nombre_usuario="cuenta-parcial").rol,
            "administrador",
        )

    def test_model_create_and_save_store_hash(self):
        UsuarioSistema.objects.create(
            nombre_usuario="cuenta-orm",
            contraseña_hash=PLACEHOLDER_SECRET,
            rol="administrador",
        )
        assert_stored_hash(self, stored_credential("cuenta-orm"), PLACEHOLDER_SECRET)

        account = UsuarioSistema.objects.get(nombre_usuario="cuenta-orm")
        account.contraseña_hash = PLACEHOLDER_REPLACEMENT
        account.save()
        stored = stored_credential("cuenta-orm")
        assert_stored_hash(self, stored, PLACEHOLDER_REPLACEMENT)
        self.assertFalse(
            check_password(PLACEHOLDER_SECRET, stored),
            "replaced credential still matches the previous submitted value",
        )

    def _operator_client(self):
        get_user_model().objects.create_superuser(
            username=PLACEHOLDER_OPERATOR,
            email="placeholder-operator@example.com",
            password=PLACEHOLDER_OPERATOR,
        )
        client = Client()
        logged_in = client.login(
            username=PLACEHOLDER_OPERATOR,
            password=PLACEHOLDER_OPERATOR,
        )
        self.assertTrue(logged_in)
        return client

    def test_admin_add_stores_hash(self):
        client = self._operator_client()
        response = client.post(
            reverse("admin:usuarios_sistema_usuariosistema_add"),
            {
                "nombre_usuario": "cuenta-admin-alta",
                "contraseña_hash": PLACEHOLDER_SECRET,
                "rol": "administrador",
                "_save": "Save",
            },
        )
        self.assertEqual(response.status_code, 302)
        assert_stored_hash(
            self, stored_credential("cuenta-admin-alta"), PLACEHOLDER_SECRET
        )

    def test_admin_change_stores_new_hash(self):
        UsuarioSistema.objects.create(
            nombre_usuario="cuenta-admin-cambio",
            contraseña_hash=PLACEHOLDER_SECRET,
            rol="vendedor",
        )
        account = UsuarioSistema.objects.get(nombre_usuario="cuenta-admin-cambio")
        client = self._operator_client()
        response = client.post(
            reverse("admin:usuarios_sistema_usuariosistema_change", args=[account.pk]),
            {
                "nombre_usuario": "cuenta-admin-cambio",
                "contraseña_hash": PLACEHOLDER_REPLACEMENT,
                "rol": "vendedor",
                "_save": "Save",
            },
        )
        self.assertEqual(response.status_code, 302)
        stored = stored_credential("cuenta-admin-cambio")
        assert_stored_hash(self, stored, PLACEHOLDER_REPLACEMENT)
        self.assertFalse(
            check_password(PLACEHOLDER_SECRET, stored),
            "replaced credential still matches the previous submitted value",
        )

    def test_admin_change_resubmitting_stored_value_keeps_hash(self):
        UsuarioSistema.objects.create(
            nombre_usuario="cuenta-admin-igual",
            contraseña_hash=PLACEHOLDER_SECRET,
            rol="vendedor",
        )
        before = stored_credential("cuenta-admin-igual")
        account = UsuarioSistema.objects.get(nombre_usuario="cuenta-admin-igual")
        client = self._operator_client()
        response = client.post(
            reverse("admin:usuarios_sistema_usuariosistema_change", args=[account.pk]),
            {
                "nombre_usuario": "cuenta-admin-igual",
                "contraseña_hash": before,
                "rol": "repositor",
                "_save": "Save",
            },
        )
        self.assertEqual(response.status_code, 302)
        stored = stored_credential("cuenta-admin-igual")
        self.assertEqual(stored, before)
        assert_stored_hash(self, stored, PLACEHOLDER_SECRET)
        self.assertEqual(
            UsuarioSistema.objects.get(nombre_usuario="cuenta-admin-igual").rol,
            "repositor",
        )
