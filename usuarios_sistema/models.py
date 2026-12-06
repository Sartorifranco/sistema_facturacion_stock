# usuarios_sistema/models.py
import hmac

from django.contrib.auth.hashers import check_password, identify_hasher
from django.db import models
from django.contrib.auth.models import AbstractUser # Opcional: para extender el User de Django

class UsuarioSistema(models.Model):
    # Heredar de AbstractUser sería una mejor práctica para tener toda la funcionalidad de Django User
    # Sin embargo, para un mapeo directo a tu tabla existente, podemos hacerlo así:
    nombre_usuario = models.CharField(max_length=100, unique=True, null=False, blank=False)
    contraseña_hash = models.CharField(max_length=255, null=False, blank=False) # Django maneja esto internamente
    ROL_ADMINISTRADOR = 'administrador'
    ROL_CHOICES = [
        ('administrador', 'Administrador'),
        ('vendedor', 'Vendedor'),
        ('repositor', 'Repositor'),
    ]
    rol = models.CharField(max_length=50, choices=ROL_CHOICES, default='vendedor')

    # Django REST framework trata a la instancia autenticada como request.user.
    is_authenticated = True
    is_anonymous = False
    is_active = True

    @property
    def es_administrador(self):
        return self.rol == self.ROL_ADMINISTRADOR

    def verificar_contraseña(self, contraseña):
        if not isinstance(contraseña, str) or not contraseña or not self.contraseña_hash:
            return False
        try:
            identify_hasher(self.contraseña_hash)
        except ValueError:
            # La tabla existente guarda el valor tal cual; se compara en tiempo constante.
            return hmac.compare_digest(
                self.contraseña_hash.encode('utf-8'), contraseña.encode('utf-8')
            )
        return check_password(contraseña, self.contraseña_hash)

    def __str__(self):
        return self.nombre_usuario

    class Meta:
        # Asegúrate de que el nombre de la tabla coincida exactamente con la de tu DB
        db_table = 'usuarios_sistema'
