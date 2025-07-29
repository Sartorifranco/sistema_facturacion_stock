# clientes/models.py
from django.db import models

class Cliente(models.Model):
    nombre = models.CharField(max_length=100, null=False, blank=False)
    apellido = models.CharField(max_length=100, blank=True, null=True)
    dni = models.CharField(max_length=20, unique=True, blank=True, null=True)
    telefono = models.CharField(max_length=50, blank=True, null=True)
    email = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"{self.nombre} {self.apellido}"

    class Meta:
        db_table = 'clientes' # Nombre de la tabla en tu DB