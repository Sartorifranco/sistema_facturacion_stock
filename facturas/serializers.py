# facturas/serializers.py
from rest_framework import serializers
from .models import Factura, DetalleFactura
# Si quieres anidar los objetos Cliente y UsuarioSistema en la Factura
from clientes.serializers import ClienteSerializer
from usuarios_sistema.serializers import UsuarioSistemaSerializer
from productos.serializers import ProductoSerializer # Para el detalle de factura

from clientes.models import Cliente
from usuarios_sistema.models import UsuarioSistema
from productos.models import Producto # Aunque no se usa directamente en FacturaSerializer, sí en DetalleFacturaSerializer si lo modificaras.

class DetalleFacturaSerializer(serializers.ModelSerializer):
    # Opcional: Para mostrar el nombre del producto en el detalle al leer
    id_producto_nombre = serializers.ReadOnlyField(source='id_producto.nombre')

    class Meta:
        model = DetalleFactura
        fields = '__all__'
        # fields = ['id', 'id_factura', 'id_producto', 'id_producto_nombre', 'cantidad', 'precio_unitario']

class FacturaSerializer(serializers.ModelSerializer):
    # Para mostrar el objeto Cliente completo en la respuesta de la factura (lectura)
    id_cliente = ClienteSerializer(read_only=True)
    # Si quieres enviar el ID del cliente al crear/actualizar la factura
    id_cliente_id = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(), source='id_cliente', write_only=True
    )

    id_usuario_sistema = UsuarioSistemaSerializer(read_only=True)
    id_usuario_sistema_id = serializers.PrimaryKeyRelatedField(
        queryset=UsuarioSistema.objects.all(), source='id_usuario_sistema', write_only=True
    )

    # Para incluir los detalles de la factura anidados en la factura misma
    detalles = DetalleFacturaSerializer(many=True, read_only=True, source='detallefactura_set')
    # Nota: 'detallefactura_set' es el nombre por defecto del Many-to-One inverso

    class Meta:
        model = Factura
        fields = '__all__'
        # fields = ['id', 'id_cliente', 'id_cliente_id', 'id_usuario_sistema', 'id_usuario_sistema_id',
        #           'fecha_factura', 'total_factura', 'detalles']