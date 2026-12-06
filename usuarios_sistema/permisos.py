# usuarios_sistema/permisos.py
from rest_framework.permissions import BasePermission

from .models import UsuarioSistema


def es_administrador(usuario):
    return isinstance(usuario, UsuarioSistema) and usuario.es_administrador


def es_mismo_usuario(usuario, objetivo):
    return isinstance(usuario, UsuarioSistema) and usuario.pk == objetivo.pk


class AdministradorOPropioUsuario(BasePermission):
    """Solo un administrador crea o borra cuentas; el resto solo accede a su propia fila."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if view.action in ('create', 'destroy'):
            return es_administrador(request.user)
        return True

    def has_object_permission(self, request, view, obj):
        return es_administrador(request.user) or es_mismo_usuario(request.user, obj)
