# usuarios_sistema/models.py
from django.contrib.auth.hashers import check_password, make_password
from django.db import models

CAMPO_CONTRASEÑA = 'contraseña_hash'


class UsuarioSistema(models.Model):
    # Heredar de AbstractUser sería una mejor práctica para tener toda la funcionalidad de Django User
    # Sin embargo, para un mapeo directo a tu tabla existente, podemos hacerlo así:
    nombre_usuario = models.CharField(max_length=100, unique=True, null=False, blank=False)
    # Solo guarda hashes de Django: save() hashea cualquier valor que no sea el hash leído de la
    # base o generado por set_password(), así que asignar una contraseña en texto plano es seguro.
    contraseña_hash = models.CharField(max_length=255, null=False, blank=False)
    ROL_CHOICES = [
        ('administrador', 'Administrador'),
        ('vendedor', 'Vendedor'),
        ('repositor', 'Repositor'),
    ]
    rol = models.CharField(max_length=50, choices=ROL_CHOICES, default='vendedor')

    def __str__(self):
        return self.nombre_usuario

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._hash_conocido = instance.__dict__.get(CAMPO_CONTRASEÑA)
        return instance

    def refresh_from_db(self, using=None, fields=None, **kwargs):
        super().refresh_from_db(using=using, fields=fields, **kwargs)
        if fields is None or CAMPO_CONTRASEÑA in fields:
            self._hash_conocido = self.__dict__.get(CAMPO_CONTRASEÑA)

    def set_password(self, raw_password):
        self.contraseña_hash = make_password(raw_password)
        self._hash_conocido = self.contraseña_hash

    def check_password(self, raw_password):
        return check_password(raw_password, self.contraseña_hash)

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        escribe_contraseña = CAMPO_CONTRASEÑA in self.__dict__ and (
            update_fields is None or CAMPO_CONTRASEÑA in update_fields
        )
        if not escribe_contraseña or self.contraseña_hash == getattr(self, '_hash_conocido', None):
            return super().save(*args, **kwargs)

        valor_enviado = self.contraseña_hash
        hash_previo = getattr(self, '_hash_conocido', None)
        self.set_password(valor_enviado)
        try:
            super().save(*args, **kwargs)
        except Exception:
            self.contraseña_hash = valor_enviado
            self._hash_conocido = hash_previo
            raise

    class Meta:
        # Asegúrate de que el nombre de la tabla coincida exactamente con la de tu DB
        db_table = 'usuarios_sistema'
