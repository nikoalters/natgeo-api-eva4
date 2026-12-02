"""Rutas de la API (PPT 3: router de DRF en un urls.py propio de la app)."""

from django.urls import path
from drf_spectacular.utils import extend_schema, extend_schema_view
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework import routers
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from .portal import guia
from .api import (
    ConsultaViewSet, DocumentalViewSet, LogoutView, PagoViewSet, PerfilView,
    RegistroView, ResenaViewSet, UsuarioViewSet,
)

class RaizAPI(routers.APIRootView):
    """API REST del Call Center National Geographic (Evaluación 4).

    Lectura pública del catálogo y reseñas. Para crear o modificar datos,
    obtenga un token en /api/auth/token/ y envíelo en el encabezado
    Authorization: Bearer <token>. Guía completa en /api/guia/.
    """

    def get_view_name(self):
        return 'API National Geographic'


class Router(routers.DefaultRouter):
    APIRootView = RaizAPI


router = Router()

# Las vistas de Simple JWT se agrupan en la sección "Autenticación" de Swagger
token_view = extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Login: obtener access y refresh'))(TokenObtainPairView)
refresh_view = extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Renovar el access token'))(TokenRefreshView)
verify_view = extend_schema_view(post=extend_schema(tags=['Autenticación'], summary='Verificar un token'))(TokenVerifyView)
router.register('documentales', DocumentalViewSet, 'documentales')
router.register('resenas', ResenaViewSet, 'resenas')
router.register('consultas', ConsultaViewSet, 'consultas')
router.register('pagos', PagoViewSet, 'pagos')
router.register('usuarios', UsuarioViewSet, 'usuarios')

urlpatterns = [
    # Autenticación JWT (Simple JWT)
    path('auth/registro/', RegistroView.as_view(), name='api_registro'),
    path('auth/token/', token_view.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', refresh_view.as_view(), name='token_refresh'),
    path('auth/token/verify/', verify_view.as_view(), name='token_verify'),
    path('auth/logout/', LogoutView.as_view(), name='api_logout'),
    path('auth/perfil/', PerfilView.as_view(), name='api_perfil'),

    # Guía visual de la API
    path('guia/', guia, name='api_guia'),

    # Documentación (Swagger / ReDoc generados desde el código)
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

urlpatterns += router.urls
