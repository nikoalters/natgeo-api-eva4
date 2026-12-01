from django.contrib import admin
from guardian.admin import GuardedModelAdmin

from .models import Pago


@admin.register(Pago)
class PagoAdmin(GuardedModelAdmin):
    list_display = ('orden_compra', 'usuario', 'plan', 'monto', 'estado', 'creado', 'vigente_hasta')
    list_filter = ('estado', 'plan')
    search_fields = ('orden_compra', 'usuario__usuario', 'token')
    readonly_fields = ('respuesta_transbank', 'creado', 'actualizado')
