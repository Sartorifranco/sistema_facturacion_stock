# usuarios_sistema/views.py
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .autenticacion import TOKEN_KEYWORD, emitir_token
from .models import UsuarioSistema
from .permisos import AdministradorOPropioUsuario, es_administrador
from .serializers import LoginSerializer, UsuarioSistemaSerializer

class UsuarioSistemaViewSet(viewsets.ModelViewSet):
    queryset = UsuarioSistema.objects.all()
    serializer_class = UsuarioSistemaSerializer
    permission_classes = [IsAuthenticated, AdministradorOPropioUsuario]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list' and not es_administrador(self.request.user):
            queryset = queryset.filter(pk=self.request.user.pk)
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            # La fila se bloquea hasta guardar, así las comprobaciones de rol y
            # contraseña actual valen para el mismo estado que se sobrescribe.
            queryset = queryset.select_for_update()
        return queryset

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_update(self, serializer):
        usuario = serializer.instance
        datos = serializer.validated_data

        if 'rol' in datos and datos['rol'] != usuario.rol and not es_administrador(self.request.user):
            raise PermissionDenied('Solo un administrador puede cambiar el rol.')

        if 'contraseña_hash' in datos and not usuario.verificar_contraseña(datos.get('contraseña_actual')):
            raise PermissionDenied('La contraseña actual no es correcta.')

        serializer.save()


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        usuario = UsuarioSistema.objects.filter(nombre_usuario=datos['nombre_usuario']).first()
        if usuario is None or not usuario.verificar_contraseña(datos['contraseña']):
            raise AuthenticationFailed('Usuario o contraseña incorrectos.')

        return Response(
            {
                'token': emitir_token(usuario),
                'tipo': TOKEN_KEYWORD,
                'usuario': {
                    'id': usuario.pk,
                    'nombre_usuario': usuario.nombre_usuario,
                    'rol': usuario.rol,
                },
            },
            status=status.HTTP_200_OK,
        )

    def get_authenticate_header(self, request):
        return TOKEN_KEYWORD
