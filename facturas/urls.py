from rest_framework.routers import DefaultRouter
from .views import FacturaViewSet, DetalleFacturaViewSet

router = DefaultRouter()
router.register(r'facturas', FacturaViewSet)
router.register(r'detalle-facturas', DetalleFacturaViewSet)
urlpatterns = router.urls