from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'
    verbose_name = 'API REST'

    def ready(self):
        # Registra las señales que asignan permisos de Guardian
        from . import signals  # noqa: F401
