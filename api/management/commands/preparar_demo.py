"""Deja la base lista para usar (se ejecuta en build.sh al desplegar en Render).

1. Carga el catálogo inicial de documentales si la tabla está vacía.
2. Crea el administrador si se definieron ADMIN_USUARIO, ADMIN_CORREO y
   ADMIN_PASSWORD como variables de entorno (no se guardan claves en el código).
3. Si se define DEMO_PASSWORD, crea cuentas de prueba (dos clientes y un
   técnico) con reseñas y una consulta, para revisar los permisos de Guardian.
4. Asigna los permisos de Django Guardian a reseñas y consultas que existían
   antes de la Evaluación 4.

Se puede ejecutar varias veces sin duplicar nada.
"""

import os

from django.core.management.base import BaseCommand
from django.utils import timezone
from guardian.shortcuts import assign_perm

from documentales.models import Documental, Resena
from documentales.views import crear_documentales_predeterminados
from online.models import Preguntas, Respuesta, Usuario


class Command(BaseCommand):
    help = 'Carga datos iniciales, crea el admin desde variables de entorno y sincroniza permisos de Guardian.'

    def handle(self, *args, **options):
        if not Documental.objects.exists():
            crear_documentales_predeterminados()
            self.stdout.write(f'Catálogo cargado: {Documental.objects.count()} documentales.')

        usuario = (os.environ.get('ADMIN_USUARIO') or '').strip()
        correo = (os.environ.get('ADMIN_CORREO') or '').strip()
        password = (os.environ.get('ADMIN_PASSWORD') or '').strip()
        if usuario and correo and password:
            admin = (
                Usuario.objects.filter(usuario=usuario).first()
                or Usuario.objects.filter(correo=correo).first()
            )
            if admin is None:
                Usuario.objects.create_superuser(correo=correo, usuario=usuario, password=password)
                self.stdout.write(f'Administrador "{usuario}" creado.')
            else:
                # Mantiene el admin sincronizado con las variables de entorno
                admin.usuario = usuario
                admin.admin = admin.tecnico = admin.is_superuser = admin.activo = True
                admin.set_password(password)
                admin.save()
                self.stdout.write(f'Administrador "{usuario}" actualizado.')
        else:
            self.stdout.write('ADMIN_USUARIO, ADMIN_CORREO o ADMIN_PASSWORD no definidos: no se creó el administrador.')

        demo_password = (os.environ.get('DEMO_PASSWORD') or '').strip()
        if demo_password:
            self.crear_demo(demo_password)

        for resena in Resena.objects.select_related('usuario'):
            assign_perm('documentales.change_resena', resena.usuario, resena)
            assign_perm('documentales.delete_resena', resena.usuario, resena)
        for consulta in Preguntas.objects.select_related('Usuario'):
            for permiso in ('view_preguntas', 'change_preguntas', 'delete_preguntas'):
                assign_perm(f'online.{permiso}', consulta.Usuario, consulta)
        self.stdout.write(self.style.SUCCESS('Permisos de Guardian sincronizados.'))

    def crear_demo(self, password):
        """Cuentas y datos de ejemplo (solo si no existen)."""
        cuentas = [
            ('ana_explora', 'Ana', 'Rojas', {'perfil': 'estudiante', 'tema_favorito': 'oceanos'}),
            ('beto_explora', 'Alberto', 'Muñoz', {'perfil': 'docente', 'tema_favorito': 'exploracion'}),
            ('tecnico_ng', 'Tamara', 'González', {'tecnico': True}),
        ]
        usuarios = {}
        for usuario, nombre, apellido, extra in cuentas:
            obj = Usuario.objects.filter(usuario=usuario).first()
            if obj is None:
                obj = Usuario.objects.create_user(
                    correo=f'{usuario}@natgeo-demo.cl', usuario=usuario, password=password,
                    nombre=nombre, apellido=apellido, **extra,
                )
                self.stdout.write(f'Cuenta de prueba "{usuario}" creada.')
            usuarios[usuario] = obj

        ana, beto, tecnico = usuarios['ana_explora'], usuarios['beto_explora'], usuarios['tecnico_ng']
        resenas = [
            (ana, 'Secrets of the Whales', 5, 'fauna', 'Increíble ver cómo se comunican las familias de ballenas.'),
            (ana, 'Free Solo', 5, 'aventura', 'No pude respirar en la última escalada.'),
            (beto, 'Free Solo', 4, 'paisajes', 'Las tomas de El Capitán son impresionantes.'),
            (beto, 'Fire of Love', 5, 'ciencia', 'Ideal para mostrar en clases de ciencias de la Tierra.'),
            (beto, 'Jane', 4, 'fauna', 'Un retrato muy humano de Jane Goodall.'),
        ]
        for usuario, titulo, puntos, destacado, comentario in resenas:
            documental = Documental.objects.filter(titulo=titulo).first()
            if documental and not Resena.objects.filter(usuario=usuario, documental=documental).exists():
                Resena.objects.create(usuario=usuario, documental=documental, puntuacion=puntos,
                                      destacado=destacado, comentario=comentario)

        free_solo = Documental.objects.filter(titulo='Free Solo').first()
        if not Preguntas.objects.filter(Usuario=ana).exists():
            consulta = Preguntas.objects.create(
                Usuario=ana, Documental=free_solo, Fecha_creacion=timezone.now(),
                Titulo='Free Solo en 4K', Pregunta='¿El documental Free Solo está disponible en 4K?',
                Categoria='contenido', Estado='en_proceso', Prioridad='media',
            )
            Respuesta.objects.create(
                id_Pregunta=consulta, Usuario=tecnico, FechaHora=timezone.now(),
                Respuesta='Hola Ana, sí: Free Solo está disponible en 4K para todos los planes.',
            )
        if not Preguntas.objects.filter(Usuario=beto).exists():
            Preguntas.objects.create(
                Usuario=beto, Fecha_creacion=timezone.now(),
                Titulo='Material para clases', Pregunta='¿Tienen guías educativas para usar Fire of Love en el aula?',
                Categoria='educativo', Estado='abierto', Prioridad='baja',
            )
        self.stdout.write('Datos de prueba listos.')
