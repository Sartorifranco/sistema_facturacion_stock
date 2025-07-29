# facturas/models.py
from django.db import models
from clientes.models import Cliente # Importa el modelo de la app 'clientes'
from usuarios_sistema.models import UsuarioSistema # Importa el modelo de la app 'usuarios_sistema'

class Factura(models.Model):
    id_cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, db_column='id_cliente') # No borrar cliente si tiene facturas
    id_usuario_sistema = models.ForeignKey(UsuarioSistema, on_delete=models.PROTECT, db_column='id_usuario_sistema') # No borrar usuario si generó facturas
    fecha_factura = models.DateTimeField(auto_now_add=True) # Se establece automáticamente al crear
    total_factura = models.DecimalField(max_digits=10, decimal_places=2, null=False, blank=False)

    def __str__(self):
        return f"Factura {self.id} - Cliente: {self.id_cliente.nombre}"

    class Meta:
        db_table = 'facturas' # Nombre de la tabla en tu DB

class DetalleFactura(models.Model):
    id_factura = models.ForeignKey(Factura, on_delete=models.CASCADE, db_column='id_factura') # Si se borra la factura, se borran los detalles
    id_producto = models.ForeignKey('productos.Producto', on_delete=models.PROTECT, db_column='id_producto') # No borrar producto si está en un detalle
    cantidad = models.IntegerField(null=False, blank=False)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, null=False, blank=False)

    def __str__(self):
        return f"Detalle Factura {self.id_factura.id} - Producto: {self.id_producto.nombre}"

    class Meta:
        db_table = 'detalle_facturas' # Nombre de la tabla en tu DB
        unique_together = ('id_factura', 'id_producto') # Un producto solo puede aparecer una vez por factura