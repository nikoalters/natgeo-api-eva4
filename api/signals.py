"""Django Guardian: asignar permisos por objeto al dueño.

Se usan señales post_save para que funcione igual si el objeto se crea desde
la API, desde el sitio web o desde el admin de Django.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from guardian.shortcuts import assign_perm

from documentales.models import Resena
from online.models import Preguntas


@receiver(post_save, sender=Resena)
def permisos_resena(sender, instance, created, **kwargs):
    if created:
        # El autor puede editar y borrar SU reseña (no las de otros)
        assign_perm('documentales.change_resena', instance.usuario, instance)
        assign_perm('documentales.delete_resena', instance.usuario, instance)


@receiver(post_save, sender=Preguntas)
def permisos_consulta(sender, instance, created, **kwargs):
    if created:
        # El cliente ve, edita y borra SU consulta; el personal ve todas
        for permiso in ('view_preguntas', 'change_preguntas', 'delete_preguntas'):
            assign_perm(f'online.{permiso}', instance.Usuario, instance)
