# usuarios_sistema/views.py
from rest_framework import viewsets
from .models import UsuarioSistema
from .serializers import UsuarioSistemaSerializer

class UsuarioSistemaViewSet(viewsets.ModelViewSet):
    queryset = UsuarioSistema.objects.all()
    serializer_class = UsuarioSistemaSerializer