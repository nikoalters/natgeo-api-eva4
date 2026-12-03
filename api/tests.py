"""Pruebas automáticas de la API REST (Evaluación 4).

Ejecutar:  python manage.py test api
Webpay se simula con unittest.mock para no depender de internet.
"""

from datetime import timedelta
from unittest import mock

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from documentales.models import Documental, Resena
from online.models import Preguntas, Usuario
from pagos.models import Pago


def crear_usuario(usuario, **extra):
    return Usuario.objects.create_user(
        correo=f'{usuario}@example.com', usuario=usuario, password='Clave-segura-123', **extra
    )


class BaseAPITest(APITestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_superuser(
            correo='admin@example.com', usuario='admin', password='Clave-segura-123'
        )
        self.ana = crear_usuario('ana')
        self.beto = crear_usuario('beto')
        self.tecnico = crear_usuario('tecnico', tecnico=True)
        self.doc = Documental.objects.create(
            titulo='Free Solo', tema='exploracion', clasificacion='TE+7',
            duracion=100, anio=2018, disponibilidad='disponible',
        )
        Documental.objects.create(
            titulo='Secrets of the Whales', tema='oceanos', clasificacion='TE',
            duracion=180, anio=2021, disponibilidad='disponible',
        )

    def login_jwt(self, usuario):
        """Obtiene un access token con Simple JWT y lo pone en el cliente."""
        r = self.client.post(reverse('token_obtain_pair'),
                             {'usuario': usuario, 'password': 'Clave-segura-123'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {r.data["access"]}')
        return r.data


class AutenticacionTests(BaseAPITest):
    def test_registro_devuelve_tokens(self):
        r = self.client.post(reverse('api_registro'), {
            'usuario': 'nuevo', 'correo': 'nuevo@example.com', 'password': 'Clave-segura-123',
            'perfil': 'estudiante', 'tema_favorito': 'oceanos',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn('access', r.data)
        self.assertEqual(r.data['usuario']['rol'], 'cliente')

    def test_registro_rechaza_clave_debil(self):
        r = self.client.post(reverse('api_registro'), {
            'usuario': 'debil', 'correo': 'debil@example.com', 'password': '12345678',
        }, format='json')
        self.assertEqual(r.status_code, 400)

    def test_login_jwt_y_perfil(self):
        tokens = self.login_jwt('ana')
        self.assertIn('refresh', tokens)
        r = self.client.get(reverse('api_perfil'))
        self.assertEqual(r.data['usuario'], 'ana')
        self.assertFalse(r.data['suscripcion_activa'])

    def test_clave_incorrecta(self):
        r = self.client.post(reverse('token_obtain_pair'),
                             {'usuario': 'ana', 'password': 'mala'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_perfil_sin_token(self):
        self.assertEqual(self.client.get(reverse('api_perfil')).status_code, 401)

    def test_refresh_y_logout(self):
        tokens = self.login_jwt('ana')
        r = self.client.post(reverse('token_refresh'), {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 200)
        nuevo_refresh = r.data['refresh']  # ROTATE_REFRESH_TOKENS=True
        r = self.client.post(reverse('api_logout'), {'refresh': nuevo_refresh}, format='json')
        self.assertEqual(r.status_code, 205)
        # El refresh queda en la lista negra
        r = self.client.post(reverse('token_refresh'), {'refresh': nuevo_refresh}, format='json')
        self.assertEqual(r.status_code, 401)


class DocumentalesAPITests(BaseAPITest):
    def test_lista_publica_y_filtros(self):
        r = self.client.get(reverse('documentales-list'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['count'], 2)
        r = self.client.get(reverse('documentales-list'), {'tema': 'oceanos'})
        self.assertEqual([d['titulo'] for d in r.data['results']], ['Secrets of the Whales'])
        r = self.client.get(reverse('documentales-list'), {'search': 'solo'})
        self.assertEqual(r.data['count'], 1)
        self.assertIn('/Documentales/', r.data['results'][0]['url_ficha'])

    def test_cliente_no_puede_crear(self):
        self.login_jwt('ana')
        r = self.client.post(reverse('documentales-list'), {'titulo': 'X'}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_anonimo_no_puede_crear(self):
        r = self.client.post(reverse('documentales-list'), {'titulo': 'X'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_admin_crud_completo(self):
        self.login_jwt('admin')
        r = self.client.post(reverse('documentales-list'), {
            'titulo': 'Jane', 'tema': 'naturaleza', 'clasificacion': 'TE',
            'duracion': 90, 'anio': 2017, 'sinopsis': 'Jane Goodall',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        url = reverse('documentales-detail', args=[r.data['id']])
        r = self.client.patch(url, {'disponibilidad': 'proximamente'}, format='json')
        self.assertEqual(r.data['disponibilidad'], 'proximamente')
        self.assertEqual(self.client.delete(url).status_code, 204)


class ResenasGuardianTests(BaseAPITest):
    def crear_resena(self, usuario='ana'):
        self.login_jwt(usuario)
        r = self.client.post(reverse('resenas-list'), {
            'documental': self.doc.id, 'puntuacion': 5, 'destacado': 'aventura',
            'comentario': 'Increíble',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        return r.data['id']

    def test_guardian_asigna_permisos_al_autor(self):
        rid = self.crear_resena()
        resena = Resena.objects.get(id=rid)
        self.assertTrue(self.ana.has_perm('documentales.change_resena', resena))
        self.assertFalse(self.beto.has_perm('documentales.change_resena', resena))
        # Sin permiso global: el permiso es solo sobre ESA reseña
        self.assertFalse(Usuario.objects.get(id=self.ana.id).has_perm('documentales.change_resena'))

    def test_autor_edita_y_otro_no(self):
        rid = self.crear_resena()
        url = reverse('resenas-detail', args=[rid])
        self.assertEqual(self.client.patch(url, {'puntuacion': 4}, format='json').status_code, 200)
        self.login_jwt('beto')
        self.assertEqual(self.client.patch(url, {'puntuacion': 1}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        # Un técnico tampoco edita reseñas ajenas
        self.login_jwt('tecnico')
        self.assertEqual(self.client.delete(url).status_code, 403)
        # El administrador sí puede moderar
        self.login_jwt('admin')
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_una_resena_por_documental(self):
        self.crear_resena()
        r = self.client.post(reverse('resenas-list'), {
            'documental': self.doc.id, 'puntuacion': 3, 'destacado': 'fauna', 'comentario': 'Otra',
        }, format='json')
        self.assertEqual(r.status_code, 400)

    def test_promedio_en_documental_y_mias(self):
        self.crear_resena()
        r = self.client.get(reverse('documentales-detail', args=[self.doc.id]))
        self.assertEqual(r.data['promedio_puntuacion'], 5.0)
        self.assertEqual(r.data['total_resenas'], 1)
        r = self.client.get(reverse('resenas-mias'))
        self.assertEqual(r.data['count'], 1)


class ConsultasGuardianTests(BaseAPITest):
    def crear_consulta(self, usuario='ana'):
        self.login_jwt(usuario)
        r = self.client.post(reverse('consultas-list'), {
            'Titulo': 'Disponibilidad', 'Pregunta': '¿Cuándo vuelve Free Solo?',
            'Categoria': 'contenido', 'Documental': self.doc.id,
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_crear_consulta_integrada_con_documental(self):
        data = self.crear_consulta()
        self.assertEqual(data['Estado'], 'abierto')
        self.assertEqual(data['Prioridad'], 'media')
        self.assertEqual(data['documental_info']['titulo'], 'Free Solo')
        self.assertIn(f'/Documentales/{self.doc.id}/', data['documental_info']['url_ficha'])

    def test_cliente_solo_ve_sus_consultas(self):
        self.crear_consulta('ana')
        id_beto = self.crear_consulta('beto')['idPregunta']
        self.login_jwt('ana')
        r = self.client.get(reverse('consultas-list'))
        self.assertEqual(r.data['count'], 1)
        # La consulta de otro cliente no existe para ella (404, no 403)
        r = self.client.get(reverse('consultas-detail', args=[id_beto]))
        self.assertEqual(r.status_code, 404)

    def test_cliente_no_cambia_estado(self):
        cid = self.crear_consulta()['idPregunta']
        r = self.client.patch(reverse('consultas-detail', args=[cid]), {'Estado': 'resuelto'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Preguntas.objects.get(idPregunta=cid).Estado, 'abierto')

    def test_personal_ve_todo_y_cambia_estado(self):
        cid = self.crear_consulta()['idPregunta']
        self.login_jwt('tecnico')
        self.assertEqual(self.client.get(reverse('consultas-list')).data['count'], 1)
        r = self.client.patch(reverse('consultas-detail', args=[cid]), {'Estado': 'resuelto'}, format='json')
        self.assertEqual(r.data['Estado'], 'resuelto')

    def test_conversacion(self):
        cid = self.crear_consulta()['idPregunta']
        url = reverse('consultas-respuestas', args=[cid])
        self.login_jwt('tecnico')
        r = self.client.post(url, {'Respuesta': 'Vuelve en enero.'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data['es_personal'])
        self.assertEqual(Preguntas.objects.get(idPregunta=cid).Estado, 'en_proceso')
        self.login_jwt('ana')
        r = self.client.post(url, {'Respuesta': 'Gracias'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(self.client.get(url).data), 2)
        self.login_jwt('beto')
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_categoria_no_permitida(self):
        self.login_jwt('ana')
        r = self.client.post(reverse('consultas-list'), {
            'Titulo': 'x', 'Pregunta': 'y', 'Categoria': 'hardware',
        }, format='json')
        self.assertEqual(r.status_code, 400)

    def test_usuarios_solo_personal(self):
        self.login_jwt('ana')
        self.assertEqual(self.client.get(reverse('usuarios-list')).status_code, 403)
        self.login_jwt('admin')
        self.assertEqual(self.client.get(reverse('usuarios-list')).status_code, 200)


def transaccion_simulada(estado='AUTHORIZED', codigo=0):
    """Reemplaza el cliente de Transbank por uno falso."""
    tx = mock.Mock()
    tx.create.return_value = {'token': 'tok' + 'a' * 61, 'url': 'https://webpay3gint.transbank.cl/webpayserver/initTransaction'}

    def commit(token):
        pago = Pago.objects.get(token=token)
        return {
            'status': estado, 'response_code': codigo, 'amount': pago.monto,
            'buy_order': pago.orden_compra, 'authorization_code': '1213',
            'payment_type_code': 'VN', 'installments_number': 0,
            'card_detail': {'card_number': '6623'},
        }
    tx.commit.side_effect = commit
    return tx


class WebpayTests(BaseAPITest):
    def iniciar(self, usuario='ana', plan='explorador_mensual'):
        self.login_jwt(usuario)
        return self.client.post(reverse('pagos-iniciar'), {'plan': plan}, format='json')

    def test_planes_publicos(self):
        r = self.client.get(reverse('pagos-planes'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual({p['plan'] for p in r.data}, {'explorador_mensual', 'explorador_anual'})

    def test_iniciar_requiere_login(self):
        r = self.client.post(reverse('pagos-iniciar'), {'plan': 'explorador_mensual'}, format='json')
        self.assertEqual(r.status_code, 401)

    @mock.patch('pagos.webpay._transaccion')
    def test_flujo_completo_aprobado(self, tx):
        tx.return_value = transaccion_simulada()
        r = self.iniciar()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['pago']['estado'], 'pendiente')
        self.assertIn('/Suscripcion/webpay/ir/', r.data['abrir_en_navegador'])
        # La return_url que recibe Transbank apunta a nuestro retorno
        self.assertTrue(tx.return_value.create.call_args[0][3].endswith('/Suscripcion/webpay/retorno/'))

        # Transbank devuelve al usuario con token_ws
        token = r.data['token']
        resp = self.client.post(reverse('webpay_retorno'), {'token_ws': token})
        self.assertContains(resp, 'Pago aprobado')
        pago = Pago.objects.get(token=token)
        self.assertEqual(pago.estado, 'autorizado')
        self.assertEqual(pago.ultimos_digitos, '6623')
        self.assertGreater(pago.vigente_hasta, timezone.now() + timedelta(days=29))

        # Beneficio: la siguiente consulta entra con prioridad alta
        r = self.client.get(reverse('api_perfil'))
        self.assertTrue(r.data['suscripcion_activa'])
        r = self.client.post(reverse('consultas-list'), {
            'Titulo': 'Hola', 'Pregunta': 'Soy suscriptora', 'Categoria': 'otros',
        }, format='json')
        self.assertEqual(r.data['Prioridad'], 'alta')

    @mock.patch('pagos.webpay._transaccion')
    def test_pago_rechazado(self, tx):
        tx.return_value = transaccion_simulada(estado='FAILED', codigo=-1)
        token = self.iniciar().data['token']
        resp = self.client.get(reverse('webpay_retorno'), {'token_ws': token})
        self.assertContains(resp, 'Pago rechazado')
        self.assertEqual(Pago.objects.get(token=token).estado, 'rechazado')

    @mock.patch('pagos.webpay._transaccion')
    def test_usuario_anula(self, tx):
        tx.return_value = transaccion_simulada()
        orden = self.iniciar().data['pago']['orden_compra']
        resp = self.client.post(reverse('webpay_retorno'), {
            'TBK_TOKEN': 'x', 'TBK_ORDEN_COMPRA': orden, 'TBK_ID_SESION': 'usuario-1',
        })
        self.assertContains(resp, 'Pago anulado')
        self.assertEqual(Pago.objects.get(orden_compra=orden).estado, 'anulado')

    @mock.patch('pagos.webpay._transaccion')
    def test_commit_una_sola_vez(self, tx):
        tx.return_value = transaccion_simulada()
        token = self.iniciar().data['token']
        self.client.post(reverse('webpay_retorno'), {'token_ws': token})
        self.client.post(reverse('webpay_retorno'), {'token_ws': token})  # recarga
        self.assertEqual(tx.return_value.commit.call_count, 1)

    @mock.patch('pagos.webpay._transaccion')
    def test_guardian_pagos_privados(self, tx):
        tx.return_value = transaccion_simulada()
        pago_id = self.iniciar('ana').data['pago']['id']
        self.assertEqual(self.client.get(reverse('pagos-list')).data['count'], 1)
        self.login_jwt('beto')
        self.assertEqual(self.client.get(reverse('pagos-list')).data['count'], 0)
        self.assertEqual(self.client.get(reverse('pagos-detail', args=[pago_id])).status_code, 404)
        self.login_jwt('admin')
        self.assertEqual(self.client.get(reverse('pagos-list')).data['count'], 1)

    @mock.patch('pagos.webpay._transaccion')
    def test_error_de_transbank(self, tx):
        from transbank.error.transbank_error import TransbankError
        tx.return_value.create.side_effect = TransbankError('caído', 500)
        r = self.iniciar()
        self.assertEqual(r.status_code, 502)
        self.assertEqual(Pago.objects.get().estado, 'error')


class DocumentacionTests(APITestCase):
    def test_swagger_y_schema(self):
        self.assertEqual(self.client.get(reverse('swagger')).status_code, 200)
        self.assertEqual(self.client.get(reverse('schema')).status_code, 200)


class PortalYDemoTests(APITestCase):
    def test_guia_muestra_endpoints(self):
        r = self.client.get(reverse('api_guia'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'auth/token/')
        self.assertContains(r, 'Django Guardian')

    def test_api_navegable_con_tema(self):
        r = self.client.get(reverse('documentales-list'), HTTP_ACCEPT='text/html')
        self.assertContains(r, 'NatGeo <strong>API</strong>')

    def test_preparar_demo_es_idempotente(self):
        from django.core.management import call_command
        with mock.patch.dict('os.environ', {'DEMO_PASSWORD': 'Clave-segura-123'}):
            Documental.objects.create(titulo='Free Solo', tema='exploracion', clasificacion='TE+7', duracion=100, anio=2018)
            call_command('preparar_demo', verbosity=0)
            call_command('preparar_demo', verbosity=0)
        self.assertEqual(Usuario.objects.filter(usuario__in=['ana_explora', 'beto_explora', 'tecnico_ng']).count(), 3)
        ana, beto = Usuario.objects.get(usuario='ana_explora'), Usuario.objects.get(usuario='beto_explora')
        resena = Resena.objects.get(usuario=ana, documental__titulo='Free Solo')
        self.assertTrue(ana.has_perm('documentales.change_resena', resena))
        self.assertFalse(beto.has_perm('documentales.change_resena', resena))
        self.assertEqual(Preguntas.objects.filter(Usuario=ana).count(), 1)


class RetornoPrivadoTests(BaseAPITest):
    @mock.patch('pagos.webpay._transaccion')
    def test_comprobante_solo_para_el_dueno(self, tx):
        tx.return_value = transaccion_simulada()
        self.login_jwt('ana')
        r = self.client.post(reverse('pagos-iniciar'), {'plan': 'explorador_mensual'}, format='json')
        token, orden = r.data['token'], r.data['pago']['orden_compra']
        self.client.post(reverse('webpay_retorno'), {'token_ws': token})
        # Otro usuario con la orden de compra no ve el comprobante
        self.client.credentials()
        self.client.force_login(self.beto, backend='django.contrib.auth.backends.ModelBackend')
        resp = self.client.get(reverse('webpay_retorno'), {'TBK_ORDEN_COMPRA': orden, 'TBK_ID_SESION': 'x'})
        self.assertContains(resp, 'No encontramos el pago')
        self.client.force_login(self.ana, backend='django.contrib.auth.backends.ModelBackend')
        resp = self.client.get(reverse('webpay_retorno'), {'TBK_ORDEN_COMPRA': orden, 'TBK_ID_SESION': 'x'})
        self.assertContains(resp, 'Pago aprobado')


class PrepararAdminTests(APITestCase):
    def test_admin_se_crea_y_se_sincroniza(self):
        from django.core.management import call_command
        env = {'ADMIN_USUARIO': ' jefe ', 'ADMIN_CORREO': 'jefe@example.com', 'ADMIN_PASSWORD': 'Clave-1\n'}
        with mock.patch.dict('os.environ', env):
            call_command('preparar_demo', verbosity=0)
        jefe = Usuario.objects.get(usuario='jefe')
        self.assertTrue(jefe.check_password('Clave-1') and jefe.admin)
        with mock.patch.dict('os.environ', {**env, 'ADMIN_PASSWORD': 'Otra-clave-2'}):
            call_command('preparar_demo', verbosity=0)
        self.assertTrue(Usuario.objects.get(usuario='jefe').check_password('Otra-clave-2'))
        r = self.client.post(reverse('token_obtain_pair'), {'usuario': 'jefe', 'password': 'Otra-clave-2'}, format='json')
        self.assertEqual(r.status_code, 200)
