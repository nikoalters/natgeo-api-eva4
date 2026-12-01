"""Deja la base lista para usar (se ejecuta en build.sh al desplegar en Render).

1. Carga el catálogo inicial de documentales si la tabla está vacía.
2. Crea el administrador si se definieron ADMIN_USUARIO, ADMIN_CORREO y
   ADMIN_PASSWORD como variables de entorno (no se guardan claves en el código).
3. Asigna los permisos de Django Guardian a reseñas y consultas que existían
   antes de la Evaluación 4.

Se puede ejecutar varias veces sin duplicar nada.
"""

import os

from django.core.management.base import BaseCommand
from guardian.shortcuts import assign_perm

from documentales.models import Documental, Resena
from documentales.views import crear_documentales_predeterminados
from online.models import Preguntas, Usuario


class Command(BaseCommand):
    help = 'Carga datos iniciales, crea el admin desde variables de entorno y sincroniza permisos de Guardian.'

    def handle(self, *args, **options):
        if not Documental.objects.exists():
            crear_documentales_predeterminados()
            self.stdout.write(f'Catálogo cargado: {Documental.objects.count()} documentales.')

        usuario = os.environ.get('ADMIN_USUARIO')
        correo = os.environ.get('ADMIN_CORREO')
        password = os.environ.get('ADMIN_PASSWORD')
        if usuario and correo and password:
            if Usuario.objects.filter(usuario=usuario).exists():
                self.stdout.write(f'El administrador "{usuario}" ya existe.')
            else:
                Usuario.objects.create_superuser(correo=correo, usuario=usuario, password=password)
                self.stdout.write(f'Administrador "{usuario}" creado.')

        for resena in Resena.objects.select_related('usuario'):
            assign_perm('documentales.change_resena', resena.usuario, resena)
            assign_perm('documentales.delete_resena', resena.usuario, resena)
        for consulta in Preguntas.objects.select_related('Usuario'):
            for permiso in ('view_preguntas', 'change_preguntas', 'delete_preguntas'):
                assign_perm(f'online.{permiso}', consulta.Usuario, consulta)
        self.stdout.write(self.style.SUCCESS('Permisos de Guardian sincronizados.'))
