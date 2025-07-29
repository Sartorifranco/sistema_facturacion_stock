# sistema_facturacion_backend/urls.py
from django.contrib import admin
from django.urls import path, include # Importa 'include'

urlpatterns = [
    path('admin/', admin.site.urls),
    # Incluye las URLs de tus APIs
    path('api/', include('usuarios_sistema.urls')),
    path('api/', include('categorias.urls')),
    path('api/', include('productos.urls')),
    path('api/', include('clientes.urls')),
    path('api/', include('proveedores.urls')),
    path('api/', include('facturas.urls')),
    path('api/', include('compras.urls')),
]