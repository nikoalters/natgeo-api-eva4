"""Permisos de la API.

- Permisos globales (por modelo): DjangoModelPermissions de DRF.
- Permisos por objeto: Django Guardian. Cuando un usuario crea una reseña,
  una consulta o un pago, se le asignan permisos SOBRE ESE OBJETO
  (ver api/signals.py). Así un cliente solo puede editar lo suyo.
"""

from rest_framework import permissions


def es_personal(user):
    """Administradores y técnicos del call center."""
    return bool(user and user.is_authenticated and (user.admin or user.tecnico))


class EsAdminOSoloLectura(permissions.DjangoModelPermissionsOrAnonReadOnly):
    """Catálogo: cualquiera lee; solo quien tenga permiso de modelo
    (add/change/delete_documental, el admin los tiene todos) puede escribir."""


class PermisoObjetoGuardian(permissions.DjangoObjectPermissions):
    """Exige el permiso de Guardian sobre el objeto para modificarlo.

    Para métodos de lectura usa 'view_<modelo>' cuando el objeto es privado
    (consultas y pagos). Para reseñas la lectura es pública (ver
    ReseñaPermiso).
    """

    perms_map = {
        'GET': ['%(app_label)s.view_%(model_name)s'],
        'OPTIONS': [],
        'HEAD': ['%(app_label)s.view_%(model_name)s'],
        'POST': ['%(app_label)s.add_%(model_name)s'],
        'PUT': ['%(app_label)s.change_%(model_name)s'],
        'PATCH': ['%(app_label)s.change_%(model_name)s'],
        'DELETE': ['%(app_label)s.delete_%(model_name)s'],
    }

    # Si es True, administradores y técnicos pueden gestionar cualquier objeto
    personal_total = True

    def has_permission(self, request, view):
        # A nivel de lista basta con estar autenticado: la lista ya se filtra
        # con get_objects_for_user. El control fino se hace por objeto.
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if self.personal_total and es_personal(request.user):
            return True
        if getattr(view, 'action', None) == 'respuestas':
            # Leer o escribir en la conversación exige poder VER la consulta
            opts = obj._meta
            return request.user.has_perm(f'{opts.app_label}.view_{opts.model_name}', obj)
        return super().has_object_permission(request, view, obj)


class ResenaPermiso(PermisoObjetoGuardian):
    """Reseñas: lectura pública, crear con login, editar/borrar solo el autor
    (permiso de Guardian sobre la reseña) o el administrador."""

    personal_total = False  # un técnico no edita reseñas ajenas
    # Las reseñas son públicas: sin permiso de lectura por objeto. Así, a quien
    # no es el autor se le responde 403 (prohibido) y no 404.
    perms_map = {**PermisoObjetoGuardian.perms_map, 'GET': [], 'HEAD': []}

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return super().has_object_permission(request, view, obj)


class SoloPersonal(permissions.BasePermission):
    """Solo administradores o técnicos del call center."""

    message = 'Solo el personal del call center puede realizar esta acción.'

    def has_permission(self, request, view):
        return es_personal(request.user)
