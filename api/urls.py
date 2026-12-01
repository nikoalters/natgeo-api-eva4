"""Rutas de la API (PPT 3: router de DRF en un urls.py propio de la app)."""

from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework import routers
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from .api import (
    ConsultaViewSet, DocumentalViewSet, LogoutView, PagoViewSet, PerfilView,
    RegistroView, ResenaViewSet, UsuarioViewSet,
)

router = routers.DefaultRouter()
router.register('documentales', DocumentalViewSet, 'documentales')
router.register('resenas', ResenaViewSet, 'resenas')
router.register('consultas', ConsultaViewSet, 'consultas')
router.register('pagos', PagoViewSet, 'pagos')
router.register('usuarios', UsuarioViewSet, 'usuarios')

urlpatterns = [
    # Autenticación JWT (Simple JWT)
    path('auth/registro/', RegistroView.as_view(), name='api_registro'),
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    path('auth/logout/', LogoutView.as_view(), name='api_logout'),
    path('auth/perfil/', PerfilView.as_view(), name='api_perfil'),

    # Documentación (Swagger / ReDoc generados desde el código)
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

urlpatterns += router.urls
