from .models import suscripcion_vigente_hasta
from django.utils import timezone


def suscripcion(request):
    """Disponible en todas las plantillas: si el usuario tiene la suscripción
    Explorador activa (para mostrar la insignia premium)."""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated or user.admin or user.tecnico:
        return {'es_suscriptor': False}
    hasta = suscripcion_vigente_hasta(user)
    return {
        'es_suscriptor': bool(hasta and hasta > timezone.now()),
        'suscripcion_hasta': hasta,
    }
