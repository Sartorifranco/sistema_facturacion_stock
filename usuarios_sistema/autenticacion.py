# usuarios_sistema/autenticacion.py
from django.conf import settings
from django.core import signing
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header

from .models import UsuarioSistema

TOKEN_SALT = 'usuarios_sistema.autenticacion.token'
TOKEN_KEYWORD = 'Bearer'


def _huella(usuario):
    # Cambiar la contraseña invalida los tokens emitidos con la anterior.
    return salted_hmac(
        TOKEN_SALT, f'{usuario.pk}:{usuario.contraseña_hash}', algorithm='sha256'
    ).hexdigest()


def emitir_token(usuario):
    return signing.dumps({'uid': usuario.pk, 'huella': _huella(usuario)}, salt=TOKEN_SALT)


class TokenUsuarioSistemaAuthentication(BaseAuthentication):
    """Autentica `Authorization: Bearer <token>` contra la tabla usuarios_sistema."""

    def authenticate(self, request):
        partes = get_authorization_header(request).split()
        if not partes or partes[0].lower() != TOKEN_KEYWORD.lower().encode():
            return None
        if len(partes) != 2:
            raise exceptions.AuthenticationFailed('Encabezado de autorización inválido.')

        try:
            token = partes[1].decode('ascii')
            datos = signing.loads(
                token,
                salt=TOKEN_SALT,
                max_age=settings.USUARIOS_SISTEMA_TOKEN_MAX_AGE,
            )
        except (UnicodeDecodeError, signing.BadSignature):
            raise exceptions.AuthenticationFailed('Token inválido o vencido.')

        if not isinstance(datos, dict):
            raise exceptions.AuthenticationFailed('Token inválido o vencido.')

        usuario = UsuarioSistema.objects.filter(pk=datos.get('uid')).first()
        huella = datos.get('huella')
        if usuario is None or not isinstance(huella, str) or not constant_time_compare(huella, _huella(usuario)):
            raise exceptions.AuthenticationFailed('Token inválido o vencido.')

        return (usuario, token)

    def authenticate_header(self, request):
        return TOKEN_KEYWORD
