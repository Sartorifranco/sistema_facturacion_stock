# proveedores/models.py
from django.db import models

class Proveedor(models.Model):
    nombre = models.CharField(max_length=255, null=False, blank=False)
    cuit = models.CharField(max_length=20, unique=True, blank=True, null=True)
    contacto = models.CharField(max_length=100, blank=True, null=True)
    telefono = models.CharField(max_length=50, blank=True, null=True)
    email = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'proveedores' # Nombre de la tabla en tu DB