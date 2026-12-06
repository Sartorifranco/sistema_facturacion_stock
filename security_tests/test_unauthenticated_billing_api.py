"""Anonymous callers must not read or change billing records.

These tests fail while the viewsets allow anonymous access. They pass once
every billing route rejects an unauthenticated caller before it reads a
record out or saves a change.

Not covered here: the router index (it only lists route names), TRACE, and
which authenticated role may change a staff role or password. There is no
login route to authenticate a role against.
"""

from decimal import Decimal
from urllib.parse import urlencode

from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase
from rest_framework.test import APIClient

from categorias.models import Categoria
from clientes.models import Cliente
from compras.models import Compra, DetalleCompra
from facturas.models import DetalleFactura, Factura
from productos.models import Producto
from proveedores.models import Proveedor
from usuarios_sistema.models import UsuarioSistema

DENIED = (401, 403)
HOST = "127.0.0.1"
STORED_PASSWORD_PLACEHOLDER = "placeholder-not-a-secret"
CUSTOMER_NATIONAL_ID = "30111222"
CUSTOMER_EMAIL = "cliente@example.com"
CUSTOMER_PHONE = "555-0100"


class AnonymousBillingApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre_categoria="Lacteos")
        cls.usuario = UsuarioSistema.objects.create(
            nombre_usuario="vendedor-uno",
            contraseña_hash=STORED_PASSWORD_PLACEHOLDER,
            rol="vendedor",
        )
        cls.cliente = Cliente.objects.create(
            nombre="Ana",
            apellido="Perez",
            dni=CUSTOMER_NATIONAL_ID,
            telefono=CUSTOMER_PHONE,
            email=CUSTOMER_EMAIL,
        )
        cls.cliente_libre = Cliente.objects.create(
            nombre="Luis",
            apellido="Libre",
            dni="20111000",
            telefono="555-0144",
            email="libre@example.com",
        )
        cls.usuario_libre = UsuarioSistema.objects.create(
            nombre_usuario="repositor-libre",
            contraseña_hash=STORED_PASSWORD_PLACEHOLDER,
            rol="repositor",
        )
        cls.categoria_libre = Categoria.objects.create(nombre_categoria="Libre")
        cls.proveedor = Proveedor.objects.create(
            nombre="Proveedor Norte",
            cuit="20-1",
            contacto="Nora",
            telefono="555-0199",
            email="proveedor@example.com",
        )
        cls.proveedor_libre = Proveedor.objects.create(
            nombre="Proveedor Libre",
            cuit="30-2",
            contacto="Lia",
            telefono="555-0155",
            email="libre-proveedor@example.com",
        )
        cls.producto = Producto.objects.create(
            nombre="Leche",
            descripcion="Descremada",
            precio=Decimal("25.50"),
            stock=4,
            id_categoria=cls.categoria,
        )
        cls.producto_libre = Producto.objects.create(
            nombre="Pan",
            descripcion="Flauta",
            precio=Decimal("3.00"),
            stock=10,
            id_categoria=cls.categoria,
        )
        cls.factura = Factura.objects.create(
            id_cliente=cls.cliente,
            id_usuario_sistema=cls.usuario,
            total_factura=Decimal("25.50"),
        )
        cls.detalle_factura = DetalleFactura.objects.create(
            id_factura=cls.factura,
            id_producto=cls.producto,
            cantidad=1,
            precio_unitario=Decimal("25.50"),
        )
        cls.compra = Compra.objects.create(
            id_proveedor=cls.proveedor,
            total_compra=Decimal("10.00"),
        )
        cls.detalle_compra = DetalleCompra.objects.create(
            id_compra=cls.compra,
            id_producto=cls.producto,
            cantidad=2,
            precio_costo=Decimal("5.00"),
        )

    def setUp(self):
        self.client = APIClient()
        self.form_client = Client(enforce_csrf_checks=True, HTTP_HOST=HOST)

    def request(self, method, path, data=None):
        extra = {"HTTP_HOST": HOST}
        call = getattr(self.client, method)
        if method in ("get", "head"):
            return call(path, **extra)
        if method == "delete":
            return call(path, **extra)
        return call(path, data or {}, format="json", **extra)

    def assert_denied(self, response, label):
        self.assertIn(
            response.status_code,
            DENIED,
            "%s allowed an anonymous caller (status %s): %r"
            % (label, response.status_code, response.content[:800]),
        )
        body = response.content.decode()
        self.assertNotIn(CUSTOMER_NATIONAL_ID, body)
        self.assertNotIn(CUSTOMER_EMAIL, body)
        self.assertNotIn(CUSTOMER_PHONE, body)
        self.assertNotIn(STORED_PASSWORD_PLACEHOLDER, body)
        self.assertNotIn("vendedor-uno", body)
        self.assertNotIn("Proveedor Norte", body)

    def test_anonymous_reads_are_denied(self):
        reads = [
            ("clientes list", "get", "/api/clientes/"),
            ("clientes list json suffix", "get", "/api/clientes.json"),
            ("clientes detail", "get", "/api/clientes/%s/" % self.cliente.pk),
            ("clientes head", "head", "/api/clientes/"),
            ("usuarios list", "get", "/api/usuarios-sistema/"),
            ("usuarios detail", "get", "/api/usuarios-sistema/%s/" % self.usuario.pk),
            ("categorias list", "get", "/api/categorias/"),
            ("categorias detail", "get", "/api/categorias/%s/" % self.categoria.pk),
            ("productos list", "get", "/api/productos/"),
            ("productos detail", "get", "/api/productos/%s/" % self.producto.pk),
            ("proveedores list", "get", "/api/proveedores/"),
            ("proveedores detail", "get", "/api/proveedores/%s/" % self.proveedor.pk),
            ("facturas list", "get", "/api/facturas/"),
            ("facturas detail", "get", "/api/facturas/%s/" % self.factura.pk),
            ("detalle facturas list", "get", "/api/detalle-facturas/"),
            (
                "detalle facturas detail",
                "get",
                "/api/detalle-facturas/%s/" % self.detalle_factura.pk,
            ),
            ("compras list", "get", "/api/compras/"),
            ("compras detail", "get", "/api/compras/%s/" % self.compra.pk),
            ("detalle compras list", "get", "/api/detalle-compras/"),
            (
                "detalle compras detail",
                "get",
                "/api/detalle-compras/%s/" % self.detalle_compra.pk,
            ),
        ]
        for label, method, path in reads:
            with self.subTest(label=label):
                self.assert_denied(self.request(method, path), label)

    def test_anonymous_options_is_denied(self):
        for path in (
            "/api/clientes/",
            "/api/usuarios-sistema/",
            "/api/categorias/",
            "/api/productos/",
            "/api/proveedores/",
            "/api/facturas/",
            "/api/detalle-facturas/",
            "/api/compras/",
            "/api/detalle-compras/",
        ):
            with self.subTest(path=path):
                response = self.client.options(path, HTTP_HOST=HOST)
                self.assert_denied(response, "OPTIONS %s" % path)

    def test_anonymous_creates_are_denied_and_not_saved(self):
        creates = [
            (
                "cliente",
                "/api/clientes/",
                {
                    "nombre": "Intruso",
                    "apellido": "Ajeno",
                    "dni": "40999888",
                    "telefono": "555-0111",
                    "email": "intruso@example.com",
                },
                Cliente,
            ),
            (
                "usuario",
                "/api/usuarios-sistema/",
                {
                    "nombre_usuario": "intruso",
                    "contraseña_hash": "replacement-placeholder",
                    "rol": "administrador",
                },
                UsuarioSistema,
            ),
            (
                "categoria",
                "/api/categorias/",
                {"nombre_categoria": "Intrusa"},
                Categoria,
            ),
            (
                "producto",
                "/api/productos/",
                {
                    "nombre": "Intruso",
                    "descripcion": "cambiado",
                    "precio": "1.00",
                    "stock": 999,
                    "id_categoria": self.categoria.pk,
                },
                Producto,
            ),
            (
                "proveedor",
                "/api/proveedores/",
                {
                    "nombre": "Intruso",
                    "cuit": "99-9",
                    "contacto": "Nadie",
                    "telefono": "555-0122",
                    "email": "intruso-proveedor@example.com",
                },
                Proveedor,
            ),
            (
                "factura",
                "/api/facturas/",
                {
                    "id_cliente_id": self.cliente.pk,
                    "id_usuario_sistema_id": self.usuario.pk,
                    "total_factura": "1.00",
                },
                Factura,
            ),
            (
                "detalle factura",
                "/api/detalle-facturas/",
                {
                    "id_factura": self.factura.pk,
                    "id_producto": self.producto_libre.pk,
                    "cantidad": 9,
                    "precio_unitario": "1.00",
                },
                DetalleFactura,
            ),
            (
                "compra",
                "/api/compras/",
                {"id_proveedor_id": self.proveedor.pk, "total_compra": "1.00"},
                Compra,
            ),
            (
                "detalle compra",
                "/api/detalle-compras/",
                {
                    "id_compra": self.compra.pk,
                    "id_producto": self.producto_libre.pk,
                    "cantidad": 9,
                    "precio_costo": "1.00",
                },
                DetalleCompra,
            ),
        ]
        for label, path, payload, model in creates:
            with self.subTest(label=label):
                before_ids = set(model.objects.values_list("pk", flat=True))
                response = self.request("post", path, payload)
                self.assert_denied(response, "POST %s" % path)
                self.assertEqual(
                    set(model.objects.values_list("pk", flat=True)),
                    before_ids,
                    "POST %s saved a row before refusing" % path,
                )

    def test_anonymous_updates_are_denied_and_do_not_change_rows(self):
        cases = [
            (
                "cliente put",
                "put",
                "/api/clientes/%s/" % self.cliente.pk,
                {
                    "nombre": "Cambiado",
                    "apellido": "Ajeno",
                    "dni": "111",
                    "telefono": "000",
                    "email": "cambiado@example.com",
                },
                lambda: self._cliente_unchanged(),
            ),
            (
                "cliente patch",
                "patch",
                "/api/clientes/%s/" % self.cliente.pk,
                {"dni": "111", "email": "cambiado@example.com"},
                lambda: self._cliente_unchanged(),
            ),
            (
                "usuario put",
                "put",
                "/api/usuarios-sistema/%s/" % self.usuario.pk,
                {
                    "nombre_usuario": "tomada",
                    "contraseña_hash": "replacement-placeholder",
                    "rol": "administrador",
                },
                lambda: self._usuario_unchanged(),
            ),
            (
                "usuario patch rol y contraseña",
                "patch",
                "/api/usuarios-sistema/%s/" % self.usuario.pk,
                {
                    "rol": "administrador",
                    "contraseña_hash": "replacement-placeholder",
                },
                lambda: self._usuario_unchanged(),
            ),
            (
                "categoria patch",
                "patch",
                "/api/categorias/%s/" % self.categoria.pk,
                {"nombre_categoria": "Cambiada"},
                lambda: self._reload(self.categoria, nombre_categoria="Lacteos"),
            ),
            (
                "producto put",
                "put",
                "/api/productos/%s/" % self.producto.pk,
                {
                    "nombre": "Cambiado",
                    "descripcion": "x",
                    "precio": "0.01",
                    "stock": 0,
                    "id_categoria": self.categoria.pk,
                },
                lambda: self._producto_unchanged(),
            ),
            (
                "producto patch stock",
                "patch",
                "/api/productos/%s/" % self.producto.pk,
                {"stock": 0, "precio": "0.01"},
                lambda: self._producto_unchanged(),
            ),
            (
                "proveedor patch",
                "patch",
                "/api/proveedores/%s/" % self.proveedor.pk,
                {"email": "cambiado@example.com", "telefono": "000"},
                lambda: self._reload(
                    self.proveedor,
                    email="proveedor@example.com",
                    telefono="555-0199",
                ),
            ),
            (
                "factura put",
                "put",
                "/api/facturas/%s/" % self.factura.pk,
                {
                    "id_cliente_id": self.cliente.pk,
                    "id_usuario_sistema_id": self.usuario.pk,
                    "total_factura": "0.01",
                },
                lambda: self._reload(self.factura, total_factura=Decimal("25.50")),
            ),
            (
                "factura patch",
                "patch",
                "/api/facturas/%s/" % self.factura.pk,
                {"total_factura": "0.01"},
                lambda: self._reload(self.factura, total_factura=Decimal("25.50")),
            ),
            (
                "detalle factura patch",
                "patch",
                "/api/detalle-facturas/%s/" % self.detalle_factura.pk,
                {"cantidad": 99, "precio_unitario": "0.01"},
                lambda: self._reload(
                    self.detalle_factura,
                    cantidad=1,
                    precio_unitario=Decimal("25.50"),
                ),
            ),
            (
                "compra patch",
                "patch",
                "/api/compras/%s/" % self.compra.pk,
                {"total_compra": "0.01"},
                lambda: self._reload(self.compra, total_compra=Decimal("10.00")),
            ),
            (
                "detalle compra patch",
                "patch",
                "/api/detalle-compras/%s/" % self.detalle_compra.pk,
                {"cantidad": 99, "precio_costo": "0.01"},
                lambda: self._reload(
                    self.detalle_compra,
                    cantidad=2,
                    precio_costo=Decimal("5.00"),
                ),
            ),
        ]
        for label, method, path, payload, unchanged in cases:
            with self.subTest(label=label):
                with transaction.atomic():
                    sid = transaction.savepoint()
                    try:
                        response = self.request(method, path, payload)
                        unchanged()
                        self.assert_denied(
                            response, "%s %s" % (method.upper(), path)
                        )
                    finally:
                        transaction.savepoint_rollback(sid)

    def test_anonymous_deletes_are_denied_and_keep_the_row(self):
        rows = [
            ("cliente", "/api/clientes/%s/" % self.cliente_libre.pk, self.cliente_libre),
            (
                "usuario",
                "/api/usuarios-sistema/%s/" % self.usuario_libre.pk,
                self.usuario_libre,
            ),
            (
                "categoria",
                "/api/categorias/%s/" % self.categoria_libre.pk,
                self.categoria_libre,
            ),
            (
                "producto",
                "/api/productos/%s/" % self.producto_libre.pk,
                self.producto_libre,
            ),
            (
                "proveedor",
                "/api/proveedores/%s/" % self.proveedor_libre.pk,
                self.proveedor_libre,
            ),
            ("factura", "/api/facturas/%s/" % self.factura.pk, self.factura),
            (
                "detalle factura",
                "/api/detalle-facturas/%s/" % self.detalle_factura.pk,
                self.detalle_factura,
            ),
            ("compra", "/api/compras/%s/" % self.compra.pk, self.compra),
            (
                "detalle compra",
                "/api/detalle-compras/%s/" % self.detalle_compra.pk,
                self.detalle_compra,
            ),
            (
                "cliente referenciado",
                "/api/clientes/%s/" % self.cliente.pk,
                self.cliente,
            ),
        ]
        for label, path, obj in rows:
            with self.subTest(label=label):
                self.assert_delete_denied(label, path, obj)

    def test_cross_site_form_post_without_csrf_token_does_not_create(self):
        """A browser form posts here with no session and no CSRF token."""
        before = Cliente.objects.count()
        payload = {
            "nombre": "DesdeFormulario",
            "apellido": "Ajeno",
            "dni": "27777000",
            "telefono": "555-0133",
            "email": "formulario@example.com",
        }
        common = {
            "HTTP_ORIGIN": "https://evil.example",
            "HTTP_REFERER": "https://evil.example/trampa",
        }
        with self.subTest(encoding="urlencoded"):
            with transaction.atomic():
                sid = transaction.savepoint()
                try:
                    urlencoded = self.form_client.post(
                        "/api/clientes/",
                        data=urlencode(payload),
                        content_type="application/x-www-form-urlencoded",
                        **common,
                    )
                    self.assertFalse(Cliente.objects.filter(dni="27777000").exists())
                    self.assertEqual(Cliente.objects.count(), before)
                    self.assert_denied(urlencoded, "urlencoded form POST /api/clientes/")
                finally:
                    transaction.savepoint_rollback(sid)
        with self.subTest(encoding="multipart"):
            with transaction.atomic():
                sid = transaction.savepoint()
                try:
                    multipart = self.form_client.post(
                        "/api/clientes/",
                        data=payload,
                        **common,
                    )
                    self.assertFalse(Cliente.objects.filter(dni="27777000").exists())
                    self.assertEqual(Cliente.objects.count(), before)
                    self.assert_denied(multipart, "multipart form POST /api/clientes/")
                finally:
                    transaction.savepoint_rollback(sid)
        with self.subTest(encoding="usuario"):
            with transaction.atomic():
                sid = transaction.savepoint()
                try:
                    user_before = set(
                        UsuarioSistema.objects.values_list("pk", flat=True)
                    )
                    user_form = self.form_client.post(
                        "/api/usuarios-sistema/",
                        data={
                            "nombre_usuario": "desde-formulario",
                            "contraseña_hash": "replacement-placeholder",
                            "rol": "administrador",
                        },
                        **common,
                    )
                    self.assertEqual(
                        set(UsuarioSistema.objects.values_list("pk", flat=True)),
                        user_before,
                    )
                    self._usuario_unchanged()
                    self.assert_denied(
                        user_form, "multipart form POST /api/usuarios-sistema/"
                    )
                finally:
                    transaction.savepoint_rollback(sid)

    def assert_delete_denied(self, label, path, obj):
        with transaction.atomic():
            sid = transaction.savepoint()
            try:
                response = self.request("delete", path)
            except ProtectedError:
                transaction.savepoint_rollback(sid)
                self.fail(
                    "%s: anonymous DELETE reached the database for %s"
                    % (label, path)
                )
            else:
                try:
                    self.assert_denied(response, "DELETE %s" % path)
                    obj.__class__.objects.get(pk=obj.pk)
                finally:
                    transaction.savepoint_rollback(sid)

    def _reload(self, obj, **expected):
        obj.refresh_from_db()
        for field, value in expected.items():
            self.assertEqual(getattr(obj, field), value)

    def _cliente_unchanged(self):
        self._reload(
            self.cliente,
            nombre="Ana",
            apellido="Perez",
            dni=CUSTOMER_NATIONAL_ID,
            telefono=CUSTOMER_PHONE,
            email=CUSTOMER_EMAIL,
        )

    def _usuario_unchanged(self):
        self._reload(
            self.usuario,
            nombre_usuario="vendedor-uno",
            contraseña_hash=STORED_PASSWORD_PLACEHOLDER,
            rol="vendedor",
        )

    def _producto_unchanged(self):
        self._reload(
            self.producto,
            nombre="Leche",
            precio=Decimal("25.50"),
            stock=4,
        )
