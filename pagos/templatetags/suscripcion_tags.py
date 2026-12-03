from django import template

from pagos.models import tiene_suscripcion_activa

register = template.Library()


@register.filter
def es_suscriptor(usuario):
    """{% if pregunta.Usuario|es_suscriptor %}: para el panel del agente."""
    return tiene_suscripcion_activa(usuario)
