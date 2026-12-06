# usuarios_sistema/urls.py
from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import LoginView, UsuarioSistemaViewSet

router = DefaultRouter()
router.register(r'usuarios-sistema', UsuarioSistemaViewSet)

urlpatterns = [
    path('auth/login/', LoginView.as_view(), name='usuarios-sistema-login'),
] + router.urls
