# compras/models.py
from django.db import models
from proveedores.models import Proveedor # Importa el modelo de la app 'proveedores'
from productos.models import Producto # Importa el modelo de la app 'productos'

class Compra(models.Model):
    id_proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, db_column='id_proveedor') # No borrar proveedor si tiene compras
    fecha_compra = models.DateField(auto_now_add=True) # Se establece automáticamente al crear
    total_compra = models.DecimalField(max_digits=10, decimal_places=2, null=False, blank=False)

    def __str__(self):
        return f"Compra {self.id} - Proveedor: {self.id_proveedor.nombre}"

    class Meta:
        db_table = 'compras' # Nombre de la tabla en tu DB

class DetalleCompra(models.Model):
    id_compra = models.ForeignKey(Compra, on_delete=models.CASCADE, db_column='id_compra') # Si se borra la compra, se borran los detalles
    id_producto = models.ForeignKey(Producto, on_delete=models.PROTECT, db_column='id_producto') # No borrar producto si está en un detalle de compra
    cantidad = models.IntegerField(null=False, blank=False)
    precio_costo = models.DecimalField(max_digits=10, decimal_places=2, null=False, blank=False)

    def __str__(self):
        return f"Detalle Compra {self.id_compra.id} - Producto: {self.id_producto.nombre}"

    class Meta:
        db_table = 'detalle_compras' # Nombre de la tabla en tu DB
        unique_together = ('id_compra', 'id_producto') # Un producto solo puede aparecer una vez por compra