"""Authorization regression tests for the billing API view sets.

Every ModelViewSet mounted under /api/ must reject a caller who sends no
session, token, or password. Staff rows use the existing ``rol`` field:
only ``administrador`` may create a staff account, delete one, or change
``rol``. Replacing ``contraseña_hash`` requires ``contraseña_actual`` to
match the stored value on the same row that the URL identifies. A match
against a different row must not authorize the write, and a rejected
write must leave both ``rol`` and ``contraseña_hash`` unchanged.

These tests fail while anonymous list, create, update, and delete succeed.
"""

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from categorias.models import Categoria
from clientes.models import Cliente
from compras.models import Compra, DetalleCompra
from facturas.models import DetalleFactura, Factura
from productos.models import Producto
from proveedores.models import Proveedor
from usuarios_sistema.models import UsuarioSistema

# Obvious placeholders. Not credentials from any deployment.
PLACEHOLDER_ADMIN = "placeholder-admin"
PLACEHOLDER_VENDEDOR = "placeholder-vendedor"
PLACEHOLDER_REPOSITOR = "placeholder-repositor"
PLACEHOLDER_TARGET = "placeholder-target"
PLACEHOLDER_NEW = "placeholder-new"
PLACEHOLDER_INTRUDER = "placeholder-intruder"

DENIED = (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)


def anonymous_client():
    return APIClient(enforce_csrf_checks=True)


def client_for(usuario):
    """Present ``usuario`` as the authenticated principal of a staff account."""
    usuario.is_authenticated = True
    usuario.is_active = True
    client = APIClient(enforce_csrf_checks=True)
    client.force_authenticate(user=usuario)
    return client


class BillingApiFixture(TestCase):
    def setUp(self):
        self.anon = anonymous_client()

        self.categoria = Categoria.objects.create(nombre_categoria="Categoria marker")
        self.categoria_libre = Categoria.objects.create(nombre_categoria="Categoria libre")

        self.admin = UsuarioSistema.objects.create(
            nombre_usuario="admin-marker",
            contraseña_hash=PLACEHOLDER_ADMIN,
            rol="administrador",
        )
        self.vendedor = UsuarioSistema.objects.create(
            nombre_usuario="vendedor-marker",
            contraseña_hash=PLACEHOLDER_VENDEDOR,
            rol="vendedor",
        )
        self.repositor = UsuarioSistema.objects.create(
            nombre_usuario="repositor-marker",
            contraseña_hash=PLACEHOLDER_REPOSITOR,
            rol="repositor",
        )
        self.target = UsuarioSistema.objects.create(
            nombre_usuario="target-marker",
            contraseña_hash=PLACEHOLDER_TARGET,
            rol="vendedor",
        )
        self.usuario_libre = UsuarioSistema.objects.create(
            nombre_usuario="libre-marker",
            contraseña_hash=PLACEHOLDER_TARGET,
            rol="repositor",
        )

        self.cliente = Cliente.objects.create(
            nombre="Ada",
            apellido="Marker",
            dni="DNI900111",
            telefono="555900111",
            email="cliente-marker@example.com",
        )
        self.cliente_libre = Cliente.objects.create(
            nombre="Libre",
            apellido="Cliente",
            dni="DNI900333",
            telefono="555900333",
            email="libre-cliente@example.com",
        )

        self.proveedor = Proveedor.objects.create(
            nombre="Proveedor marker",
            cuit="CUIT900111",
            contacto="Contacto marker",
            telefono="555800111",
            email="proveedor-marker@example.com",
        )
        self.proveedor_libre = Proveedor.objects.create(
            nombre="Proveedor libre",
            cuit="CUIT900333",
            contacto="Libre",
            telefono="555800333",
            email="libre-proveedor@example.com",
        )

        self.producto = Producto.objects.create(
            nombre="Producto marker",
            descripcion="Desc marker",
            precio="19.99",
            stock=424242,
            id_categoria=self.categoria,
        )
        self.producto_extra = Producto.objects.create(
            nombre="Producto extra",
            descripcion="Extra",
            precio="8.00",
            stock=7,
            id_categoria=self.categoria,
        )
        self.producto_libre = Producto.objects.create(
            nombre="Producto libre",
            descripcion="Libre",
            precio="3.00",
            stock=3,
            id_categoria=self.categoria_libre,
        )

        self.factura = Factura.objects.create(
            id_cliente=self.cliente,
            id_usuario_sistema=self.vendedor,
            total_factura="1234.56",
        )
        # Rows named "libre" have no protected foreign keys pointing at them,
        # so a missing permission check deletes them instead of raising.
        self.factura_libre = Factura.objects.create(
            id_cliente=self.cliente,
            id_usuario_sistema=self.admin,
            total_factura="4.00",
        )
        self.detalle_factura = DetalleFactura.objects.create(
            id_factura=self.factura,
            id_producto=self.producto,
            cantidad=2,
            precio_unitario="19.99",
        )
        self.detalle_factura_libre = DetalleFactura.objects.create(
            id_factura=self.factura_libre,
            id_producto=self.producto_extra,
            cantidad=1,
            precio_unitario="8.00",
        )

        self.compra = Compra.objects.create(
            id_proveedor=self.proveedor,
            total_compra="640.00",
        )
        self.compra_libre = Compra.objects.create(
            id_proveedor=self.proveedor,
            total_compra="5.00",
        )
        self.detalle_compra = DetalleCompra.objects.create(
            id_compra=self.compra,
            id_producto=self.producto,
            cantidad=4,
            precio_costo="10.00",
        )
        self.detalle_compra_libre = DetalleCompra.objects.create(
            id_compra=self.compra_libre,
            id_producto=self.producto_extra,
            cantidad=1,
            precio_costo="8.00",
        )

    def assert_denied(self, response, *leaked):
        self.assertIn(response.status_code, DENIED, response.content)
        content_type = response.headers.get("Content-Type", "")
        self.assertTrue(
            content_type.startswith("application/json"),
            content_type,
        )
        body = response.content.decode()
        for fragment in leaked:
            self.assertNotIn(str(fragment), body)

    def assert_snapshot(self, model, pk, snapshot):
        self.assertEqual(list(model.objects.filter(pk=pk).values()), [snapshot])


class AnonymousViewSetTests(BillingApiFixture):
    """No session, token, or password. CSRF enforcement stays on."""

    def _exercise(self, *, model, pk, sacrificial_pk, list_url, detail_url, delete_url, create_payload, update_payload, patch_payload, leaks, created_marker):
        snapshot = model.objects.filter(pk=pk).values().get()
        created_before = model.objects.count()

        with self.subTest(method="GET", url=list_url):
            listed = self.anon.get(list_url, format="json")
            self.assert_denied(listed, *leaks)

        with self.subTest(method="HEAD", url=list_url):
            headed = self.anon.head(list_url, format="json")
            self.assertIn(headed.status_code, DENIED, headed.content)

        with self.subTest(method="GET", url=detail_url):
            retrieved = self.anon.get(detail_url, format="json")
            self.assert_denied(retrieved, *leaks)

        with self.subTest(method="POST", url=list_url):
            created = self.anon.post(list_url, create_payload, format="json")
            self.assert_denied(created, *leaks)
            self.assertEqual(model.objects.count(), created_before)
            self.assertFalse(model.objects.filter(**created_marker).exists())

        with self.subTest(method="PUT", url=detail_url):
            updated = self.anon.put(detail_url, update_payload, format="json")
            self.assert_denied(updated, *leaks)
            self.assert_snapshot(model, pk, snapshot)

        with self.subTest(method="PATCH", url=detail_url):
            patched = self.anon.patch(detail_url, patch_payload, format="json")
            self.assert_denied(patched, *leaks)
            self.assert_snapshot(model, pk, snapshot)

        with self.subTest(method="DELETE", url=delete_url):
            deleted = self.anon.delete(delete_url, format="json")
            self.assert_denied(deleted)
            self.assertTrue(model.objects.filter(pk=sacrificial_pk).exists())
            self.assert_snapshot(model, pk, snapshot)

    def test_anonymous_clientes_are_rejected(self):
        self._exercise(
            model=Cliente,
            pk=self.cliente.pk,
            sacrificial_pk=self.cliente_libre.pk,
            list_url="/api/clientes/",
            detail_url=f"/api/clientes/{self.cliente.pk}/",
            delete_url=f"/api/clientes/{self.cliente_libre.pk}/",
            create_payload={
                "nombre": "Intruso",
                "apellido": "Nuevo",
                "dni": "DNI900222",
                "telefono": "555900222",
                "email": "intruso@example.com",
            },
            update_payload={
                "nombre": "Reemplazado",
                "apellido": "Marker",
                "dni": "DNI900111",
                "telefono": "000",
                "email": "changed@example.com",
            },
            patch_payload={"telefono": "000", "email": "changed@example.com"},
            leaks=["DNI900111", "cliente-marker@example.com", "555900111"],
            created_marker={"dni": "DNI900222"},
        )

    def test_anonymous_facturas_are_rejected(self):
        self._exercise(
            model=Factura,
            pk=self.factura.pk,
            sacrificial_pk=self.factura_libre.pk,
            list_url="/api/facturas/",
            detail_url=f"/api/facturas/{self.factura.pk}/",
            delete_url=f"/api/facturas/{self.factura_libre.pk}/",
            create_payload={
                "id_cliente_id": self.cliente.pk,
                "id_usuario_sistema_id": self.vendedor.pk,
                "total_factura": "77.00",
            },
            update_payload={
                "id_cliente_id": self.cliente.pk,
                "id_usuario_sistema_id": self.vendedor.pk,
                "total_factura": "9999.99",
            },
            patch_payload={"total_factura": "9999.99"},
            leaks=["1234.56", "DNI900111", "cliente-marker@example.com"],
            created_marker={"total_factura": "77.00"},
        )
        self.assertTrue(
            DetalleFactura.objects.filter(pk=self.detalle_factura_libre.pk).exists()
        )

    def test_anonymous_detalle_facturas_are_rejected(self):
        self._exercise(
            model=DetalleFactura,
            pk=self.detalle_factura.pk,
            sacrificial_pk=self.detalle_factura_libre.pk,
            list_url="/api/detalle-facturas/",
            detail_url=f"/api/detalle-facturas/{self.detalle_factura.pk}/",
            delete_url=f"/api/detalle-facturas/{self.detalle_factura_libre.pk}/",
            create_payload={
                "id_factura": self.factura.pk,
                "id_producto": self.producto_extra.pk,
                "cantidad": 9,
                "precio_unitario": "8.00",
            },
            update_payload={
                "id_factura": self.factura.pk,
                "id_producto": self.producto.pk,
                "cantidad": 50,
                "precio_unitario": "1.00",
            },
            patch_payload={"cantidad": 50},
            leaks=["Producto marker", "19.99"],
            created_marker={"id_producto": self.producto_extra.pk, "cantidad": 9},
        )

    def test_anonymous_proveedores_are_rejected(self):
        self._exercise(
            model=Proveedor,
            pk=self.proveedor.pk,
            sacrificial_pk=self.proveedor_libre.pk,
            list_url="/api/proveedores/",
            detail_url=f"/api/proveedores/{self.proveedor.pk}/",
            delete_url=f"/api/proveedores/{self.proveedor_libre.pk}/",
            create_payload={
                "nombre": "Proveedor intruso",
                "cuit": "CUIT900222",
                "contacto": "Nadie",
                "telefono": "555800222",
                "email": "intruso-proveedor@example.com",
            },
            update_payload={
                "nombre": "Proveedor cambiado",
                "cuit": "CUIT900111",
                "contacto": "Otro",
                "telefono": "000",
                "email": "changed-proveedor@example.com",
            },
            patch_payload={"email": "changed-proveedor@example.com"},
            leaks=["CUIT900111", "proveedor-marker@example.com"],
            created_marker={"cuit": "CUIT900222"},
        )

    def test_anonymous_compras_are_rejected(self):
        self._exercise(
            model=Compra,
            pk=self.compra.pk,
            sacrificial_pk=self.compra_libre.pk,
            list_url="/api/compras/",
            detail_url=f"/api/compras/{self.compra.pk}/",
            delete_url=f"/api/compras/{self.compra_libre.pk}/",
            create_payload={
                "id_proveedor_id": self.proveedor.pk,
                "total_compra": "12.00",
            },
            update_payload={
                "id_proveedor_id": self.proveedor.pk,
                "total_compra": "1.00",
            },
            patch_payload={"total_compra": "1.00"},
            leaks=["640.00", "CUIT900111"],
            created_marker={"total_compra": "12.00"},
        )

    def test_anonymous_detalle_compras_are_rejected(self):
        self._exercise(
            model=DetalleCompra,
            pk=self.detalle_compra.pk,
            sacrificial_pk=self.detalle_compra_libre.pk,
            list_url="/api/detalle-compras/",
            detail_url=f"/api/detalle-compras/{self.detalle_compra.pk}/",
            delete_url=f"/api/detalle-compras/{self.detalle_compra_libre.pk}/",
            create_payload={
                "id_compra": self.compra.pk,
                "id_producto": self.producto_extra.pk,
                "cantidad": 6,
                "precio_costo": "4.00",
            },
            update_payload={
                "id_compra": self.compra.pk,
                "id_producto": self.producto.pk,
                "cantidad": 80,
                "precio_costo": "1.00",
            },
            patch_payload={"cantidad": 80},
            leaks=["Producto marker"],
            created_marker={"id_producto": self.producto_extra.pk, "cantidad": 6},
        )

    def test_anonymous_productos_are_rejected(self):
        self._exercise(
            model=Producto,
            pk=self.producto.pk,
            sacrificial_pk=self.producto_libre.pk,
            list_url="/api/productos/",
            detail_url=f"/api/productos/{self.producto.pk}/",
            delete_url=f"/api/productos/{self.producto_libre.pk}/",
            create_payload={
                "nombre": "Producto intruso",
                "descripcion": "No",
                "precio": "1.50",
                "stock": 111,
                "id_categoria": self.categoria.pk,
            },
            update_payload={
                "nombre": "Producto cambiado",
                "descripcion": "Cambiado",
                "precio": "0.01",
                "stock": 0,
                "id_categoria": self.categoria.pk,
            },
            patch_payload={"stock": 0},
            leaks=["Producto marker", "424242"],
            created_marker={"nombre": "Producto intruso"},
        )

    def test_anonymous_categorias_are_rejected(self):
        self._exercise(
            model=Categoria,
            pk=self.categoria.pk,
            sacrificial_pk=self.categoria_libre.pk,
            list_url="/api/categorias/",
            detail_url=f"/api/categorias/{self.categoria.pk}/",
            delete_url=f"/api/categorias/{self.categoria_libre.pk}/",
            create_payload={"nombre_categoria": "Categoria intrusa"},
            update_payload={"nombre_categoria": "Categoria cambiada"},
            patch_payload={"nombre_categoria": "Categoria cambiada"},
            leaks=["Categoria marker"],
            created_marker={"nombre_categoria": "Categoria intrusa"},
        )

    def test_anonymous_cannot_create_or_overwrite_staff(self):
        before = UsuarioSistema.objects.count()
        snapshot = UsuarioSistema.objects.filter(pk=self.vendedor.pk).values().get()

        with self.subTest(method="GET", url="/api/usuarios-sistema/"):
            listed = self.anon.get("/api/usuarios-sistema/", format="json")
            self.assert_denied(
                listed, "vendedor-marker", "admin-marker", PLACEHOLDER_VENDEDOR
            )

        with self.subTest(method="GET", url="detail"):
            retrieved = self.anon.get(
                f"/api/usuarios-sistema/{self.vendedor.pk}/",
                format="json",
            )
            self.assert_denied(retrieved, "vendedor-marker", PLACEHOLDER_VENDEDOR)

        with self.subTest(method="POST"):
            created = self.anon.post(
                "/api/usuarios-sistema/",
                {
                    "nombre_usuario": "intruder-admin",
                    "contraseña_hash": PLACEHOLDER_INTRUDER,
                    "rol": "administrador",
                },
                format="json",
            )
            self.assert_denied(created, "intruder-admin")
            self.assertEqual(UsuarioSistema.objects.count(), before)
            self.assertFalse(
                UsuarioSistema.objects.filter(nombre_usuario="intruder-admin").exists()
            )

        with self.subTest(method="PUT"):
            replaced = self.anon.put(
                f"/api/usuarios-sistema/{self.vendedor.pk}/",
                {
                    "nombre_usuario": "vendedor-marker",
                    "contraseña_hash": PLACEHOLDER_NEW,
                    "rol": "administrador",
                },
                format="json",
            )
            self.assert_denied(replaced, PLACEHOLDER_NEW)
            self.assert_snapshot(UsuarioSistema, self.vendedor.pk, snapshot)

        with self.subTest(method="PATCH"):
            patched = self.anon.patch(
                f"/api/usuarios-sistema/{self.vendedor.pk}/",
                {"contraseña_hash": PLACEHOLDER_NEW, "rol": "administrador"},
                format="json",
            )
            self.assert_denied(patched, PLACEHOLDER_NEW)
            self.assert_snapshot(UsuarioSistema, self.vendedor.pk, snapshot)

        with self.subTest(method="DELETE"):
            deleted = self.anon.delete(
                f"/api/usuarios-sistema/{self.usuario_libre.pk}/",
                format="json",
            )
            self.assert_denied(deleted)
            self.assertTrue(
                UsuarioSistema.objects.filter(pk=self.usuario_libre.pk).exists()
            )
            self.assert_snapshot(UsuarioSistema, self.vendedor.pk, snapshot)


class StaffRoleAndPasswordTests(BillingApiFixture):
    """Authenticated staff are not interchangeable with an administrator."""

    def test_vendedor_can_read_and_write_customers(self):
        client = client_for(self.vendedor)
        listed = client.get("/api/clientes/", format="json")
        self.assertEqual(listed.status_code, status.HTTP_200_OK, listed.content)
        self.assertIn("DNI900111", listed.content.decode())

        created = client.post(
            "/api/clientes/",
            {
                "nombre": "Cliente vendedor",
                "apellido": "Nuevo",
                "dni": "DNI900444",
                "telefono": "555900444",
                "email": "vendedor-cliente@example.com",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        self.assertTrue(Cliente.objects.filter(dni="DNI900444").exists())

    def test_repositor_can_read_stock_but_not_create_staff(self):
        client = client_for(self.repositor)
        listed = client.get("/api/productos/", format="json")
        self.assertEqual(listed.status_code, status.HTTP_200_OK, listed.content)
        self.assertIn("424242", listed.content.decode())

        before = UsuarioSistema.objects.count()
        created = client.post(
            "/api/usuarios-sistema/",
            {
                "nombre_usuario": "intruder-from-repositor",
                "contraseña_hash": PLACEHOLDER_INTRUDER,
                "rol": "administrador",
            },
            format="json",
        )
        self.assert_denied(created, "intruder-from-repositor")
        self.assertEqual(UsuarioSistema.objects.count(), before)

    def test_vendedor_cannot_create_change_role_or_delete_staff(self):
        client = client_for(self.vendedor)
        before = UsuarioSistema.objects.count()
        target = UsuarioSistema.objects.filter(pk=self.target.pk).values().get()

        created = client.post(
            "/api/usuarios-sistema/",
            {
                "nombre_usuario": "intruder-from-vendedor",
                "contraseña_hash": PLACEHOLDER_INTRUDER,
                "rol": "administrador",
            },
            format="json",
        )
        self.assert_denied(created)
        self.assertEqual(UsuarioSistema.objects.count(), before)

        own_role = client.patch(
            f"/api/usuarios-sistema/{self.vendedor.pk}/",
            {"rol": "administrador"},
            format="json",
        )
        self.assert_denied(own_role)
        self.assertEqual(
            UsuarioSistema.objects.get(pk=self.vendedor.pk).rol,
            "vendedor",
        )

        other_role = client.patch(
            f"/api/usuarios-sistema/{self.target.pk}/",
            {"rol": "administrador"},
            format="json",
        )
        self.assert_denied(other_role)
        self.assert_snapshot(UsuarioSistema, self.target.pk, target)

        deleted = client.delete(
            f"/api/usuarios-sistema/{self.usuario_libre.pk}/",
            format="json",
        )
        self.assert_denied(deleted)
        self.assertTrue(UsuarioSistema.objects.filter(pk=self.usuario_libre.pk).exists())

    def test_administrador_can_create_staff_and_change_role(self):
        client = client_for(self.admin)
        created = client.post(
            "/api/usuarios-sistema/",
            {
                "nombre_usuario": "nuevo-vendedor",
                "contraseña_hash": PLACEHOLDER_INTRUDER,
                "rol": "vendedor",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        self.assertEqual(
            UsuarioSistema.objects.get(nombre_usuario="nuevo-vendedor").rol,
            "vendedor",
        )

        changed = client.patch(
            f"/api/usuarios-sistema/{self.target.pk}/",
            {"rol": "repositor"},
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK, changed.content)
        target = UsuarioSistema.objects.get(pk=self.target.pk)
        self.assertEqual(target.rol, "repositor")
        self.assertEqual(target.contraseña_hash, PLACEHOLDER_TARGET)

        deleted = client.delete(
            f"/api/usuarios-sistema/{self.usuario_libre.pk}/",
            format="json",
        )
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT, deleted.content)
        self.assertFalse(UsuarioSistema.objects.filter(pk=self.usuario_libre.pk).exists())

    def test_password_replacement_without_current_password_is_rejected(self):
        client = client_for(self.vendedor)
        response = client.patch(
            f"/api/usuarios-sistema/{self.vendedor.pk}/",
            {"contraseña_hash": PLACEHOLDER_NEW},
            format="json",
        )
        self.assert_denied(response, PLACEHOLDER_NEW)
        self.assertEqual(
            UsuarioSistema.objects.get(pk=self.vendedor.pk).contraseña_hash,
            PLACEHOLDER_VENDEDOR,
        )

    def test_password_replacement_uses_the_target_row(self):
        # The caller is an administrator and knows their own placeholder.
        # That value is not the target row's stored value, so the target
        # password and role must stay as they were.
        client = client_for(self.admin)
        response = client.patch(
            f"/api/usuarios-sistema/{self.target.pk}/",
            {
                "contraseña_hash": PLACEHOLDER_NEW,
                "contraseña_actual": PLACEHOLDER_ADMIN,
            },
            format="json",
        )
        self.assert_denied(response, PLACEHOLDER_NEW)
        target = UsuarioSistema.objects.get(pk=self.target.pk)
        self.assertEqual(target.contraseña_hash, PLACEHOLDER_TARGET)
        self.assertEqual(target.rol, "vendedor")

    def test_rejected_role_escalation_does_not_replace_password(self):
        client = client_for(self.vendedor)
        response = client.patch(
            f"/api/usuarios-sistema/{self.vendedor.pk}/",
            {
                "rol": "administrador",
                "contraseña_hash": PLACEHOLDER_NEW,
                "contraseña_actual": PLACEHOLDER_VENDEDOR,
            },
            format="json",
        )
        self.assert_denied(response, PLACEHOLDER_NEW)
        stored = UsuarioSistema.objects.get(pk=self.vendedor.pk)
        self.assertEqual(stored.rol, "vendedor")
        self.assertEqual(stored.contraseña_hash, PLACEHOLDER_VENDEDOR)

    def test_owner_can_replace_password_with_that_rows_current_password(self):
        client = client_for(self.vendedor)
        response = client.patch(
            f"/api/usuarios-sistema/{self.vendedor.pk}/",
            {
                "contraseña_hash": PLACEHOLDER_NEW,
                "contraseña_actual": PLACEHOLDER_VENDEDOR,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        stored = UsuarioSistema.objects.get(pk=self.vendedor.pk)
        self.assertEqual(stored.contraseña_hash, PLACEHOLDER_NEW)
        self.assertEqual(stored.rol, "vendedor")
        self.assertNotIn(PLACEHOLDER_NEW, response.content.decode())
        self.assertNotIn(PLACEHOLDER_VENDEDOR, response.content.decode())
