from django.contrib import admin
from guardian.admin import GuardedModelAdmin

from .models import Preguntas, Respuesta, Usuario


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'correo', 'perfil', 'admin', 'tecnico', 'activo')
    list_filter = ('admin', 'tecnico', 'perfil')
    search_fields = ('usuario', 'correo', 'nombre', 'apellido')
    exclude = ('password',)


# GuardedModelAdmin agrega el botón "Permisos de objeto" (Django Guardian)
@admin.register(Preguntas)
class PreguntasAdmin(GuardedModelAdmin):
    list_display = ('idPregunta', 'Titulo', 'Usuario', 'Documental', 'Estado', 'Prioridad', 'Fecha_creacion')
    list_filter = ('Estado', 'Prioridad', 'Categoria')
    search_fields = ('Titulo', 'Pregunta')


@admin.register(Respuesta)
class RespuestaAdmin(admin.ModelAdmin):
    list_display = ('idRespuesta', 'id_Pregunta', 'Usuario', 'FechaHora')
