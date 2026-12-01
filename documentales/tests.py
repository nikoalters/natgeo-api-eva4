from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from online.forms import PreguntasForm, ModificarPreguntaForm
from online.ia_utils import AsistenteIA
from online.models import Preguntas, Respuesta, Usuario
from .models import Documental, Resena


class DocumentalesTests(TestCase):
    def setUp(self):
        self.cliente = self.crear_usuario('cliente', 'cliente@example.com')
        self.otro = self.crear_usuario('otro', 'otro@example.com')
        self.tecnico = self.crear_usuario('tecnico', 'tecnico@example.com', tecnico=True)
        self.admin = self.crear_usuario('admin', 'admin@example.com', admin=True)
        self.doc = Documental.objects.create(
            titulo='Free Solo', tema='exploracion', clasificacion='TE+7',
            duracion=100, anio=2018, sinopsis='Escalada en Yosemite.')
        self.doc2 = Documental.objects.create(
            titulo='Jane', tema='naturaleza', clasificacion='TE',
            duracion=90, anio=2017, disponibilidad='proximamente')

    def crear_usuario(self, nombre, correo, **campos):
        user = Usuario.objects.create(usuario=nombre, correo=correo, **campos)
        user.set_password('test-password-123')
        user.save()
        return user

    def crear_consulta(self, usuario, documental=None, titulo='Consulta'):
        return Preguntas.objects.create(
            Titulo=titulo, Pregunta='¿Está disponible?', Fecha_creacion=timezone.now(),
            Usuario=usuario, Documental=documental)

    # ----- Catálogo -----

    def test_lista_carga_catalogo_inicial_si_esta_vacio(self):
        Documental.objects.all().delete()
        response = self.client.get(reverse('documentales_lista'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Documental.objects.count(), 8)

    def test_busqueda_y_filtros(self):
        url = reverse('documentales_lista')
        r = self.client.get(url, {'q': 'yosemite'})
        self.assertEqual(list(r.context['documentales']), [self.doc])
        r = self.client.get(url, {'tema': 'naturaleza'})
        self.assertEqual(list(r.context['documentales']), [self.doc2])
        r = self.client.get(url, {'disponibilidad': 'proximamente'})
        self.assertEqual(list(r.context['documentales']), [self.doc2])

    def test_ficha_muestra_boton_de_consulta_para_cliente(self):
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
        self.assertContains(r, f'/Inicio/{self.cliente.id}/?documental={self.doc.id}')

    # ----- Recorrido completo: documental -> consulta -> respuesta -> historial -----

    def test_recorrido_completo(self):
        # 1. El cliente abre el formulario desde la ficha: viene precargado
        self.client.force_login(self.cliente)
        url_inicio = reverse('inicio', args=[self.cliente.id])
        r = self.client.get(url_inicio, {'documental': self.doc.id})
        self.assertEqual(r.context['form'].initial['Documental'], self.doc.id)

        # 2. Envía la consulta: queda guardada la relación con el documental
        r = self.client.post(url_inicio, {
            'Titulo': 'Consulta sobre Free Solo', 'Pregunta': '¿Tiene subtítulos?',
            'Documental': self.doc.id, 'Prioridad': 'media', 'Categoria': 'contenido',
            'Usuario': self.cliente.id, 'Fecha_creacion': timezone.now().isoformat()})
        self.assertEqual(r.status_code, 302)
        consulta = Preguntas.objects.get(Titulo='Consulta sobre Free Solo')
        self.assertEqual(consulta.Documental, self.doc)
        self.assertEqual(consulta.Estado, 'abierto')

        # 3. El técnico responde y el ticket enlaza a la ficha
        self.client.force_login(self.tecnico)
        url_ticket = reverse('respuestas', args=[self.tecnico.id, consulta.idPregunta])
        r = self.client.get(url_ticket)
        self.assertContains(r, reverse('documental_detalle', args=[self.doc.id]))
        # Se envían los campos ocultos igual que el formulario de la plantilla
        self.client.post(url_ticket, {
            'Respuesta': 'Sí, en español.', 'id_Pregunta': consulta.idPregunta,
            'Usuario': self.tecnico.id, 'FechaHora': timezone.now().isoformat()})
        self.assertEqual(Respuesta.objects.filter(id_Pregunta=consulta).count(), 1)

        # 4. El cliente ve la respuesta y el historial en su panel y en la ficha
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('respuestas', args=[self.cliente.id, consulta.idPregunta]))
        self.assertContains(r, 'Sí, en español.')
        r = self.client.get(url_inicio)
        self.assertContains(r, 'Free Solo')
        r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
        self.assertIn(consulta, r.context['consultas'])

    def test_recorrido_admin_responde_y_cambia_estado(self):
        # 1. El cliente crea una consulta sobre Free Solo desde la ficha
        self.client.force_login(self.cliente)
        self.client.post(reverse('inicio', args=[self.cliente.id]), {
            'Titulo': 'Consulta sobre Free Solo', 'Pregunta': '¿Está disponible en la plataforma?',
            'Documental': self.doc.id, 'Prioridad': 'media', 'Categoria': 'contenido',
            'Usuario': self.cliente.id, 'Fecha_creacion': timezone.now().isoformat()})
        consulta = Preguntas.objects.get(Titulo='Consulta sobre Free Solo')

        # 2. El administrador responde y cambia el estado a "Resuelto"
        self.client.force_login(self.admin)
        url_ticket = reverse('respuestas', args=[self.admin.id, consulta.idPregunta])
        self.client.post(url_ticket, {
            'Respuesta': 'Sí, Free Solo está disponible.', 'id_Pregunta': consulta.idPregunta,
            'Usuario': self.admin.id, 'FechaHora': timezone.now().isoformat()})
        r = self.client.post(reverse('modificar_pregunta', args=[consulta.idPregunta]), {
            'Titulo': consulta.Titulo, 'Pregunta': consulta.Pregunta, 'Documental': self.doc.id,
            'Estado': 'resuelto', 'Prioridad': 'media', 'Categoria': 'contenido',
            'Usuario': self.cliente.id, 'Fecha_creacion': consulta.Fecha_creacion.isoformat()})
        self.assertRedirects(r, '/Administracion/')
        consulta.refresh_from_db()
        self.assertEqual(consulta.Estado, 'resuelto')
        self.assertEqual(consulta.Documental, self.doc)  # la relación se mantiene

        # 3. El cliente ve la respuesta, el nuevo estado y el enlace a la ficha
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('respuestas', args=[self.cliente.id, consulta.idPregunta]))
        self.assertContains(r, 'Sí, Free Solo está disponible.')
        self.assertContains(r, 'Resuelto')
        url_ficha = reverse('documental_detalle', args=[self.doc.id])
        self.assertContains(r, url_ficha)
        r = self.client.get(url_ficha)
        self.assertEqual(r.status_code, 200)
        self.assertIn(consulta, r.context['consultas'])

        # 4. Otro cliente no puede leer esa conversación ni verla en la ficha
        self.client.force_login(self.otro)
        r = self.client.get(reverse('respuestas', args=[self.otro.id, consulta.idPregunta]))
        self.assertRedirects(r, f'/Inicio/{self.otro.id}/')
        r = self.client.get(url_ficha)
        self.assertNotIn(consulta, r.context['consultas'])

    # ----- Perfil de cliente National Geographic -----

    def test_registro_guarda_perfil(self):
        self.client.post(reverse('Register'), {
            'usuario': 'profe', 'correo': 'profe@example.com', 'rut': '11.111.111-1',
            'perfil': 'docente', 'tema_favorito': 'ciencia',
            'password': 'clave-segura-123', 'password_2': 'clave-segura-123'})
        nuevo = Usuario.objects.get(usuario='profe')
        self.assertEqual((nuevo.perfil, nuevo.tema_favorito), ('docente', 'ciencia'))

    def test_editar_perfil_y_recomendados(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse('mi_perfil'), {'perfil': 'estudiante', 'tema_favorito': 'naturaleza'})
        self.assertRedirects(r, f'/Inicio/{self.cliente.id}/')
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.perfil, 'estudiante')
        r = self.client.get(reverse('inicio', args=[self.cliente.id]))
        self.assertEqual(list(r.context['recomendados']), [self.doc2])  # Jane es de Naturaleza
        self.assertContains(r, 'Estudiante')

    def test_agente_ve_perfil_del_cliente(self):
        self.cliente.perfil = 'docente'
        self.cliente.save()
        consulta = self.crear_consulta(self.cliente, self.doc)
        self.client.force_login(self.tecnico)
        r = self.client.get(reverse('respuestas', args=[self.tecnico.id, consulta.idPregunta]))
        self.assertContains(r, 'Docente')

    def test_perfil_requiere_sesion(self):
        r = self.client.get(reverse('mi_perfil'))
        self.assertEqual(r.status_code, 302)

    # ----- Permisos del historial -----

    def test_cliente_solo_ve_sus_consultas_en_la_ficha(self):
        propia = self.crear_consulta(self.cliente, self.doc, 'Mía')
        ajena = self.crear_consulta(self.otro, self.doc, 'Ajena')
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
        self.assertEqual(list(r.context['consultas']), [propia])
        self.assertNotContains(r, 'Ajena')
        # Tampoco puede abrir la conversación ajena
        r = self.client.get(reverse('respuestas', args=[self.cliente.id, ajena.idPregunta]))
        self.assertEqual(r.status_code, 302)

    def test_personal_ve_todas_las_consultas_del_documental(self):
        self.crear_consulta(self.cliente, self.doc)
        self.crear_consulta(self.otro, self.doc)
        for usuario in (self.tecnico, self.admin):
            self.client.force_login(usuario)
            r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
            self.assertEqual(len(r.context['consultas']), 2)

    def test_visitante_no_ve_consultas(self):
        self.crear_consulta(self.cliente, self.doc)
        r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
        self.assertEqual(len(r.context['consultas']), 0)

    # ----- Consultas existentes y categorías -----

    def test_consulta_sin_documental_sigue_funcionando(self):
        consulta = self.crear_consulta(self.cliente)
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('respuestas', args=[self.cliente.id, consulta.idPregunta]))
        self.assertContains(r, 'Consulta general')

    def test_borrar_documental_conserva_la_consulta(self):
        consulta = self.crear_consulta(self.cliente, self.doc)
        self.client.force_login(self.admin)
        self.client.post(reverse('documental_eliminar', args=[self.doc.id]))
        consulta.refresh_from_db()
        self.assertIsNone(consulta.Documental)

    def test_categorias(self):
        nuevas = [v for v, _ in PreguntasForm().fields['Categoria'].choices]
        self.assertEqual(nuevas, ['contenido', 'educativo', 'acceso_digital', 'otros'])
        admin = [v for v, _ in ModificarPreguntaForm().fields['Categoria'].choices]
        for antigua in ('hardware', 'software', 'conexion'):
            self.assertIn(antigua, admin)

    # ----- CRUD solo administrador -----

    def test_crud_solo_administrador(self):
        datos = {'titulo': 'Nuevo', 'tema': 'oceanos', 'clasificacion': 'TE',
                 'duracion': 50, 'anio': 2024, 'disponibilidad': 'disponible'}
        self.client.force_login(self.cliente)
        self.client.post(reverse('documental_agregar'), datos)
        self.client.post(reverse('documental_eliminar', args=[self.doc.id]))
        self.assertFalse(Documental.objects.filter(titulo='Nuevo').exists())
        self.assertTrue(Documental.objects.filter(id=self.doc.id).exists())

        self.client.force_login(self.admin)
        self.client.post(reverse('documental_agregar'), datos)
        self.assertTrue(Documental.objects.filter(titulo='Nuevo').exists())
        datos['titulo'] = 'Editado'
        self.client.post(reverse('documental_editar', args=[self.doc.id]), datos)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.titulo, 'Editado')
        # Eliminar solo por POST
        r = self.client.get(reverse('documental_eliminar', args=[self.doc.id]))
        self.assertEqual(r.status_code, 405)

    # ----- Subida de imágenes -----

    def test_subir_imagen_y_mostrarla_sin_sobrescribir(self):
        import io, os, tempfile
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        def imagen_prueba():
            buffer = io.BytesIO()
            Image.new('RGB', (40, 30), '#FFCE00').save(buffer, 'PNG')
            return SimpleUploadedFile('prueba.png', buffer.getvalue(), content_type='image/png')

        datos = {'titulo': 'Free Solo', 'tema': 'exploracion', 'clasificacion': 'TE+7',
                 'duracion': 100, 'anio': 2018, 'disponibilidad': 'disponible'}
        # Carpeta temporal: no toca las imágenes reales del proyecto
        with tempfile.TemporaryDirectory() as carpeta, self.settings(MEDIA_ROOT=carpeta):
            self.client.force_login(self.admin)
            self.client.post(reverse('documental_editar', args=[self.doc.id]),
                             {**datos, 'imagen': imagen_prueba()})
            datos.update(titulo='Jane', tema='naturaleza', clasificacion='TE', duracion=90, anio=2017)
            self.client.post(reverse('documental_editar', args=[self.doc2.id]),
                             {**datos, 'imagen': imagen_prueba()})

            self.doc.refresh_from_db(); self.doc2.refresh_from_db()
            # Mismo nombre de archivo, pero Django guarda dos archivos distintos
            self.assertNotEqual(self.doc.imagen.name, self.doc2.imagen.name)
            self.assertTrue(os.path.exists(self.doc.imagen.path))
            self.assertTrue(os.path.exists(self.doc2.imagen.path))

            # La ficha y el catálogo muestran la imagen subida
            r = self.client.get(reverse('documental_detalle', args=[self.doc.id]))
            self.assertContains(r, f'src="{self.doc.imagen.url}"')
            r = self.client.get(reverse('documentales_lista'))
            self.assertContains(r, f'src="{self.doc2.imagen.url}"')

    # ----- Reseñas -----

    def test_resena_requiere_sesion(self):
        url = reverse('documental_detalle', args=[self.doc.id])
        datos = {'puntuacion': 5, 'destacado': 'paisajes', 'comentario': 'Increíble.'}
        self.client.post(url, datos)
        self.assertEqual(Resena.objects.count(), 0)

        self.client.force_login(self.cliente)
        self.client.post(url, datos)
        r = self.client.get(url)
        self.assertEqual(Resena.objects.get().usuario, self.cliente)
        self.assertEqual(r.context['promedio'], 5)

    # ----- Asistente sin API pagada -----

    @override_settings(OPENAI_API_KEY='')
    def test_asistente_funciona_sin_api(self):
        asistente = AsistenteIA()
        self.assertEqual(asistente.clasificar_pregunta('No puedo ingresar a mi cuenta'), 'acceso_digital')
        self.assertEqual(asistente.clasificar_pregunta('Material para mi clase de colegio'), 'educativo')
        self.assertIn('acceso', asistente.generar_respuesta_automatica('el video no carga'))

        self.client.force_login(self.cliente)
        r = self.client.get(reverse('inicio', args=[self.cliente.id]), {'buscar_ayuda': 'el video no carga'})
        self.assertContains(r, 'Sentimos el problema de acceso')

    def test_asistente_no_muestra_consultas_de_otros_clientes(self):
        ajena = self.crear_consulta(self.otro, titulo='Documental secreto no carga')
        Respuesta.objects.create(Respuesta='Respuesta privada', id_Pregunta=ajena,
                                 Usuario=self.tecnico, FechaHora=timezone.now())
        self.client.force_login(self.cliente)
        r = self.client.get(reverse('inicio', args=[self.cliente.id]),
                            {'buscar_ayuda': 'documental secreto no carga'})
        self.assertNotContains(r, 'Respuesta privada')
