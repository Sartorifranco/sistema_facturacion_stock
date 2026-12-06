# usuarios_sistema/views.py
from rest_framework import viewsets
from rest_framework.permissions import DjangoModelPermissions, IsAdminUser
from .models import UsuarioSistema
from .serializers import UsuarioSistemaSerializer

class UsuarioSistemaViewSet(viewsets.ModelViewSet):
    # Staff accounts, roles and password hashes: administrators only, even for reads.
    permission_classes = [IsAdminUser, DjangoModelPermissions]
    queryset = UsuarioSistema.objects.all()
    serializer_class = UsuarioSistemaSerializer