# categorias/models.py
from django.db import models

class Categoria(models.Model):
    nombre_categoria = models.CharField(max_length=100, unique=True, null=False, blank=False)

    def __str__(self):
        return self.nombre_categoria

    class Meta:
        db_table = 'categorias_productos' # Nombre de la tabla en tu DB
        verbose_name_plural = "Categorías de Productos"