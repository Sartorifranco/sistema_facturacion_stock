# compras/serializers.py
from rest_framework import serializers
from .models import Compra, DetalleCompra
from proveedores.serializers import ProveedorSerializer
from productos.serializers import ProductoSerializer

from proveedores.models import Proveedor
from productos.models import Producto

class DetalleCompraSerializer(serializers.ModelSerializer):
    id_producto_nombre = serializers.ReadOnlyField(source='id_producto.nombre')

    class Meta:
        model = DetalleCompra
        fields = '__all__'
        # fields = ['id', 'id_compra', 'id_producto', 'id_producto_nombre', 'cantidad', 'precio_costo']

class CompraSerializer(serializers.ModelSerializer):
    id_proveedor = ProveedorSerializer(read_only=True)
    id_proveedor_id = serializers.PrimaryKeyRelatedField(
        queryset=Proveedor.objects.all(), source='id_proveedor', write_only=True
    )

    detalles = DetalleCompraSerializer(many=True, read_only=True, source='detallecompra_set')

    class Meta:
        model = Compra
        fields = '__all__'
        # fields = ['id', 'id_proveedor', 'id_proveedor_id', 'fecha_compra', 'total_compra', 'detalles']