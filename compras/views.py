# compras/views.py
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from .models import Compra, DetalleCompra
from .serializers import CompraSerializer, DetalleCompraSerializer

class CompraViewSet(viewsets.ModelViewSet):
    queryset = Compra.objects.all()
    serializer_class = CompraSerializer
    permission_classes = [IsAuthenticated]

class DetalleCompraViewSet(viewsets.ModelViewSet):
    queryset = DetalleCompra.objects.all()
    serializer_class = DetalleCompraSerializer
    permission_classes = [IsAuthenticated]