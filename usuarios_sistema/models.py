# usuarios_sistema/models.py
from django.db import models
from django.contrib.auth.models import AbstractUser # Opcional: para extender el User de Django

class UsuarioSistema(models.Model):
    # Heredar de AbstractUser sería una mejor práctica para tener toda la funcionalidad de Django User
    # Sin embargo, para un mapeo directo a tu tabla existente, podemos hacerlo así:
    nombre_usuario = models.CharField(max_length=100, unique=True, null=False, blank=False)
    contraseña_hash = models.CharField(max_length=255, null=False, blank=False) # Django maneja esto internamente
    ROL_CHOICES = [
        ('administrador', 'Administrador'),
        ('vendedor', 'Vendedor'),
        ('repositor', 'Repositor'),
    ]
    rol = models.CharField(max_length=50, choices=ROL_CHOICES, default='vendedor')

    def __str__(self):
        return self.nombre_usuario

    class Meta:
        # Asegúrate de que el nombre de la tabla coincida exactamente con la de tu DB
        db_table = 'usuarios_sistema'