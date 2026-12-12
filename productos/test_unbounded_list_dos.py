"""Specs for the unbounded product-list denial of service.

These tests exercise the HTTP API. They fail while a client can store an
oversized description, list every row in one response, or repeat create and
list without a throttle. They pass once each description is capped at
DESCRIPTION_MAX_LENGTH, every collection endpoint uses page number pagination
with PAGE_SIZE, and anonymous create and list are limited to
ANON_REQUESTS_PER_MINUTE requests per minute from one address.

A rejected create or update must not write the row. A throttled create must
not insert a row.
"""

from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

DESCRIPTION_MAX_LENGTH = 2000
PAGE_SIZE = 50
ANON_REQUESTS_PER_MINUTE = 30

PRODUCT_URL = "/api/productos/"
CLIENTE_URL = "/api/clientes/"
PROVEEDOR_URL = "/api/proveedores/"
CATEGORIA_URL = "/api/categorias/"
USUARIO_URL = "/api/usuarios-sistema/"
COMPRA_URL = "/api/compras/"
DETALLE_COMPRA_URL = "/api/detalle-compras/"
FACTURA_URL = "/api/facturas/"
DETALLE_FACTURA_URL = "/api/detalle-facturas/"


class UnboundedProductListTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _product(self, nombre, descripcion="tela"):
        return {
            "nombre": nombre,
            "descripcion": descripcion,
            "precio": "12.50",
            "stock": 3,
        }

    def _post(self, url, payload, remote_addr):
        return self.client.post(url, payload, format="json", REMOTE_ADDR=remote_addr)

    def _create_products(self, count, descripcion="tela"):
        for index in range(count):
            response = self._post(
                PRODUCT_URL,
                self._product(f"producto-{index}", descripcion),
                remote_addr=f"10.1.0.{index}",
            )
            self.assertEqual(
                response.status_code,
                status.HTTP_201_CREATED,
                response.content,
            )

    def _assert_collection_is_one_page(self, url, total, remote_addr="10.9.0.1"):
        response = self.client.get(url, REMOTE_ADDR=remote_addr)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIsInstance(
            response.data,
            dict,
            "The collection must be a single page, not the whole table.",
        )
        self.assertIn("results", response.data)
        self.assertEqual(response.data["count"], total)
        self.assertLessEqual(len(response.data["results"]), PAGE_SIZE)
        self.assertLess(len(response.data["results"]), total)

        forced = self.client.get(
            url, {"page_size": total + PAGE_SIZE}, REMOTE_ADDR="10.9.0.2"
        )
        self.assertEqual(forced.status_code, status.HTTP_200_OK, forced.content)
        self.assertLessEqual(len(forced.data["results"]), PAGE_SIZE)
        self.assertLess(len(forced.data["results"]), total)
        return response

    def test_create_rejects_description_over_cap_without_storing_it(self):
        from productos.models import Producto

        oversized = "x" * (DESCRIPTION_MAX_LENGTH + 1)
        response = self._post(
            PRODUCT_URL,
            self._product("oversize", oversized),
            remote_addr="10.0.0.1",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Producto.objects.count(), 0)

    def test_create_rejects_description_near_request_body_limit_without_storing_it(self):
        from productos.models import Producto

        # Well under Django's default 2.5 MB DATA_UPLOAD_MAX_MEMORY_SIZE, so a
        # request-body limit must not be what rejects this write.
        oversized = "y" * 100_000
        response = self._post(
            PRODUCT_URL,
            self._product("near-body-limit", oversized),
            remote_addr="10.0.0.2",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Producto.objects.filter(nombre="near-body-limit").exists())

    def test_create_stores_description_at_the_cap(self):
        capped = "z" * DESCRIPTION_MAX_LENGTH
        response = self._post(
            PRODUCT_URL,
            self._product("at-cap", capped),
            remote_addr="10.0.0.3",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["descripcion"], capped)

        listed = self.client.get(PRODUCT_URL, REMOTE_ADDR="10.0.0.4")
        self.assertEqual(listed.status_code, status.HTTP_200_OK, listed.content)
        results = listed.data["results"] if isinstance(listed.data, dict) else listed.data
        self.assertTrue(any(row["descripcion"] == capped for row in results))

    def test_create_still_accepts_a_blank_description(self):
        response = self._post(
            PRODUCT_URL,
            self._product("blank", ""),
            remote_addr="10.0.0.5",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["descripcion"], "")

    def test_put_rejects_overlong_description_and_leaves_the_row(self):
        from productos.models import Producto

        created = self._post(
            PRODUCT_URL,
            self._product("editable", "original"),
            remote_addr="10.0.0.6",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        url = f"{PRODUCT_URL}{created.data['id']}/"
        response = self.client.put(
            url,
            self._product("editable", "q" * (DESCRIPTION_MAX_LENGTH + 1)),
            format="json",
            REMOTE_ADDR="10.0.0.7",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Producto.objects.get(pk=created.data["id"]).descripcion, "original")

    def test_patch_rejects_overlong_description_and_leaves_the_row(self):
        from productos.models import Producto

        created = self._post(
            PRODUCT_URL,
            self._product("patchable", "original"),
            remote_addr="10.0.0.8",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        url = f"{PRODUCT_URL}{created.data['id']}/"
        response = self.client.patch(
            url,
            {"descripcion": "p" * 100_000},
            format="json",
            REMOTE_ADDR="10.0.0.9",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Producto.objects.get(pk=created.data["id"]).descripcion, "original")

    def test_product_list_is_one_page_and_ignores_a_huge_page_size(self):
        total = PAGE_SIZE + 1
        self._create_products(total, descripcion="fila")
        first = self._assert_collection_is_one_page(PRODUCT_URL, total, remote_addr="10.2.0.1")
        second = self.client.get(PRODUCT_URL, {"page": 2}, REMOTE_ADDR="10.2.0.2")
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.content)
        self.assertIn("results", second.data)
        self.assertLessEqual(len(second.data["results"]), PAGE_SIZE)

        first_names = {row["nombre"] for row in first.data["results"]}
        second_names = {row["nombre"] for row in second.data["results"]}
        self.assertEqual(len(first_names), len(first.data["results"]))
        self.assertFalse(first_names & second_names)
        self.assertEqual(len(first_names | second_names), total)

        joined = "".join(row["descripcion"] for row in first.data["results"])
        self.assertLess(len(joined), total * len("fila"))

    def test_anonymous_create_is_throttled_before_insert(self):
        from productos.models import Producto

        address = "192.0.2.10"
        for index in range(ANON_REQUESTS_PER_MINUTE):
            response = self._post(
                PRODUCT_URL,
                self._product(f"burst-{index}"),
                remote_addr=address,
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        blocked = self._post(
            PRODUCT_URL,
            self._product("burst-blocked"),
            remote_addr=address,
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(Producto.objects.count(), ANON_REQUESTS_PER_MINUTE)
        self.assertFalse(Producto.objects.filter(nombre="burst-blocked").exists())

    def test_anonymous_product_list_is_throttled(self):
        address = "192.0.2.11"
        for _ in range(ANON_REQUESTS_PER_MINUTE):
            response = self.client.get(PRODUCT_URL, REMOTE_ADDR=address)
            self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        blocked = self.client.get(PRODUCT_URL, REMOTE_ADDR=address)
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_other_collection_endpoints_return_one_page(self):
        total = PAGE_SIZE + 1
        for index in range(total):
            address = f"10.3.0.{index}"
            cliente = self._post(
                CLIENTE_URL,
                {"nombre": f"cliente-{index}"},
                remote_addr=address,
            )
            self.assertEqual(cliente.status_code, status.HTTP_201_CREATED, cliente.content)
            proveedor = self._post(
                PROVEEDOR_URL,
                {"nombre": f"proveedor-{index}"},
                remote_addr=address,
            )
            self.assertEqual(proveedor.status_code, status.HTTP_201_CREATED, proveedor.content)
            categoria = self._post(
                CATEGORIA_URL,
                {"nombre_categoria": f"categoria-{index}"},
                remote_addr=address,
            )
            self.assertEqual(categoria.status_code, status.HTTP_201_CREATED, categoria.content)
            usuario = self._post(
                USUARIO_URL,
                {
                    "nombre_usuario": f"usuario-{index}",
                    "contraseña_hash": "not-a-secret",
                    "rol": "vendedor",
                },
                remote_addr=address,
            )
            self.assertEqual(usuario.status_code, status.HTTP_201_CREATED, usuario.content)

        proveedor_id = self.client.get(PROVEEDOR_URL, REMOTE_ADDR="10.4.0.1").data
        if isinstance(proveedor_id, dict):
            proveedor_id = proveedor_id["results"]
        proveedor_id = proveedor_id[0]["id"]
        cliente_id = self.client.get(CLIENTE_URL, REMOTE_ADDR="10.4.0.2").data
        if isinstance(cliente_id, dict):
            cliente_id = cliente_id["results"]
        cliente_id = cliente_id[0]["id"]
        usuario_id = self.client.get(USUARIO_URL, REMOTE_ADDR="10.4.0.3").data
        if isinstance(usuario_id, dict):
            usuario_id = usuario_id["results"]
        usuario_id = usuario_id[0]["id"]

        self._create_products(1, descripcion="ancla")
        product_id = self.client.get(PRODUCT_URL, REMOTE_ADDR="10.4.0.4").data
        if isinstance(product_id, dict):
            product_id = product_id["results"]
        product_id = product_id[0]["id"]

        compra_ids = []
        factura_ids = []
        for index in range(total):
            address = f"10.5.0.{index}"
            compra = self._post(
                COMPRA_URL,
                {"id_proveedor_id": proveedor_id, "total_compra": "15.00"},
                remote_addr=address,
            )
            self.assertEqual(compra.status_code, status.HTTP_201_CREATED, compra.content)
            compra_ids.append(compra.data["id"])
            factura = self._post(
                FACTURA_URL,
                {
                    "id_cliente_id": cliente_id,
                    "id_usuario_sistema_id": usuario_id,
                    "total_factura": "20.00",
                },
                remote_addr=address,
            )
            self.assertEqual(factura.status_code, status.HTTP_201_CREATED, factura.content)
            factura_ids.append(factura.data["id"])

        for index, (compra_id, factura_id) in enumerate(zip(compra_ids, factura_ids)):
            address = f"10.6.0.{index}"
            detalle_compra = self._post(
                DETALLE_COMPRA_URL,
                {
                    "id_compra": compra_id,
                    "id_producto": product_id,
                    "cantidad": 1,
                    "precio_costo": "4.00",
                },
                remote_addr=address,
            )
            self.assertEqual(
                detalle_compra.status_code,
                status.HTTP_201_CREATED,
                detalle_compra.content,
            )
            detalle_factura = self._post(
                DETALLE_FACTURA_URL,
                {
                    "id_factura": factura_id,
                    "id_producto": product_id,
                    "cantidad": 1,
                    "precio_unitario": "8.00",
                },
                remote_addr=address,
            )
            self.assertEqual(
                detalle_factura.status_code,
                status.HTTP_201_CREATED,
                detalle_factura.content,
            )

        self._assert_collection_is_one_page(CLIENTE_URL, total, "10.8.0.1")
        self._assert_collection_is_one_page(PROVEEDOR_URL, total, "10.8.0.2")
        self._assert_collection_is_one_page(CATEGORIA_URL, total, "10.8.0.3")
        self._assert_collection_is_one_page(USUARIO_URL, total, "10.8.0.4")
        self._assert_collection_is_one_page(COMPRA_URL, total, "10.8.0.5")
        self._assert_collection_is_one_page(FACTURA_URL, total, "10.8.0.6")
        self._assert_collection_is_one_page(DETALLE_COMPRA_URL, total, "10.8.0.7")
        self._assert_collection_is_one_page(DETALLE_FACTURA_URL, total, "10.8.0.8")
