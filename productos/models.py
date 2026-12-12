# productos/models.py
from django.db import models
from categorias.models import Categoria # Importa el modelo de la app 'categorias'

class Producto(models.Model):
    nombre = models.CharField(max_length=255, null=False, blank=False)
    descripcion = models.TextField(max_length=2000, blank=True, null=True)
    precio = models.DecimalField(max_digits=10, decimal_places=2, null=False, blank=False)
    stock = models.IntegerField(null=False, blank=False)
    # Clave foránea a Categoria
    id_categoria = models.ForeignKey(Categoria, on_delete=models.SET_NULL, null=True, blank=True, db_column='id_categoria')

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'productos' # Nombre de la tabla en tu DB