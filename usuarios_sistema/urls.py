# usuarios_sistema/urls.py
from rest_framework.routers import DefaultRouter
from .views import UsuarioSistemaViewSet

router = DefaultRouter()
router.register(r'usuarios-sistema', UsuarioSistemaViewSet)

urlpatterns = router.urls