# productos/serializers.py
from rest_framework import serializers
from .models import Producto
from categorias.serializers import CategoriaSerializer # Importa el serializer de Categorias

class ProductoSerializer(serializers.ModelSerializer):
    # Para mostrar la información de la categoría en lugar solo del ID
    # Podemos usar un SerializerMethodField o una relación anidada.
    # Usaremos una relación de read_only para simplicidad y que muestre el nombre.
    # Opcional: Esto asume que tienes un campo 'nombre_categoria' en tu modelo Categoria
    # id_categoria_nombre = serializers.ReadOnlyField(source='id_categoria.nombre_categoria') # Muestra el nombre de la categoría

    # Si quieres que el campo id_categoria sea el nombre de la categoría al leer, pero el ID al escribir:
    # id_categoria = CategoriaSerializer(read_only=True, source='id_categoria') # Al leer, muestra el objeto Categoria
    # id_categoria_id = serializers.PrimaryKeyRelatedField(queryset=Categoria.objects.all(), source='id_categoria', write_only=True) # Al escribir, espera el ID

    # La forma más común para FKs es simplemente el ID al escribir y el ID al leer,
    # y luego en el frontend hacer otra petición para obtener el detalle si es necesario,
    # O usar un Serializer anidado si siempre quieres el detalle.
    # Por ahora, mantendremos el id_categoria como un campo normal, esperando el ID.

    class Meta:
        model = Producto
        fields = '__all__'
        # fields = ['id', 'nombre', 'descripcion', 'precio', 'stock', 'id_categoria', 'id_categoria_nombre']