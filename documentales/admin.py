from django.contrib import admin
from guardian.admin import GuardedModelAdmin

from .models import Documental, Resena


@admin.register(Documental)
class DocumentalAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'tema', 'anio', 'disponibilidad')
    list_filter = ('tema', 'disponibilidad')
    search_fields = ('titulo',)


# GuardedModelAdmin agrega el botón "Permisos de objeto" (Django Guardian)
@admin.register(Resena)
class ResenaAdmin(GuardedModelAdmin):
    list_display = ('documental', 'usuario', 'puntuacion', 'fecha')
    list_filter = ('puntuacion', 'destacado')
