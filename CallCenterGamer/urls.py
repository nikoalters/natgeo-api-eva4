"""CallCenterGamer URL Configuration"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from online.views import Index, Inicio, RegisterView, LoginView, ViewRespuestas, logout_view, MiPerfil
from administracion.views import IndexAdmin, BorrarPregunta, GestionUsuarios, EliminarUsuario, ModificarPregunta, AnalyticsIA

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', Index, name='index'),
    path('Administracion/', IndexAdmin, name='administracion'),
    path('AnalyticsIA/', AnalyticsIA, name='analytics_ia'),
    path('Login/', LoginView.as_view(), name='Login'),
    path('Register/', RegisterView.as_view(), name='Register'),
    path('Inicio/<int:id>/', Inicio, name='inicio'),
    path('Perfil/', MiPerfil, name='mi_perfil'),

    # Usar vista personalizada para logout
    path('Logout/', logout_view, name='Logout'),

    path('Respuesta/<int:idUser>/<int:idPregunta>/', ViewRespuestas, name='respuestas'),
    path('BorrarPregunta/<int:idUser>/<int:idPregunta>/', BorrarPregunta, name='borrar_pregunta'),
    path('GestionUsuarios/', GestionUsuarios, name='gestion_usuarios'),
    path('EliminarUsuario/<int:idUser>/', EliminarUsuario, name='eliminar_usuario'),
    path('ModificarPregunta/<int:idPregunta>/', ModificarPregunta, name='modificar_pregunta'),

    # Catálogo de documentales National Geographic (app documentales)
    path('Documentales/', include('documentales.urls')),

    # Evaluación 4: API REST (Django REST Framework + Simple JWT + Guardian)
    path('api/', include('api.urls')),
    # Login/logout de la API navegable de DRF (sesión)
    path('api-auth/', include('rest_framework.urls')),
    # Evaluación 4: integración externa Webpay Plus (suscripción)
    path('Suscripcion/', include('pagos.urls')),
]

# Servir imágenes subidas durante el desarrollo
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

