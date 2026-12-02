"""ViewSets de la API (PPT 3: archivo api.py con las clases ViewSet).

Cada ViewSet entrega el CRUD completo (GET, POST, PUT, PATCH, DELETE) y el
router de api/urls.py le asigna las rutas automáticamente.
"""

from django.db.models import Avg, Count
from django.urls import reverse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from guardian.shortcuts import get_objects_for_user
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from documentales.models import Documental, Resena
from online.models import Preguntas, Respuesta, Usuario
from pagos import webpay
from pagos.models import Pago, tiene_suscripcion_activa
from pagos.views import url_retorno

from .permissions import (
    EsAdminOSoloLectura, PermisoObjetoGuardian, ResenaPermiso, SoloPersonal, es_personal,
)
from .serializers import (
    ConsultaPersonalSerializer, ConsultaSerializer, DocumentalSerializer,
    IniciarPagoSerializer, PagoIniciadoSerializer, PagoSerializer, RegistroSerializer,
    ResenaSerializer, RespuestaSerializer, UsuarioSerializer,
)


class NombreEnEspanolMixin:
    """Títulos en español en la API navegable (en vez de "Documental List")."""

    nombre = ''

    def get_view_name(self):
        if getattr(self, 'name', None):  # acciones con nombre propio
            return self.name
        if getattr(self, 'suffix', None) == 'Instance':
            return f'{self.nombre} · detalle'
        return self.nombre or super().get_view_name()


# ---------------------------------------------------------------------------
# Autenticación (Simple JWT entrega /token/ y /token/refresh/ en urls.py)
# ---------------------------------------------------------------------------
@extend_schema(tags=['Autenticación'], responses={201: UsuarioSerializer})
class RegistroView(generics.CreateAPIView):
    """Crea una cuenta de cliente y devuelve sus tokens JWT."""

    serializer_class = RegistroSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()
        refresh = RefreshToken.for_user(usuario)
        return Response({
            'usuario': UsuarioSerializer(usuario, context={'request': request}).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }, status=status.HTTP_201_CREATED)


@extend_schema(tags=['Autenticación'])
class PerfilView(generics.RetrieveUpdateAPIView):
    """Datos del usuario dueño del token (GET) y edición de su perfil (PATCH)."""

    serializer_class = UsuarioSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'patch', 'options']

    def get_object(self):
        return self.request.user


@extend_schema(
    tags=['Autenticación'],
    request={'application/json': {'type': 'object', 'properties': {'refresh': {'type': 'string'}}}},
    responses={205: None},
)
class LogoutView(APIView):
    """Cierra la sesión: invalida (blacklist) el refresh token."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            RefreshToken(request.data.get('refresh', '')).blacklist()
        except TokenError:
            return Response({'detail': 'Refresh token inválido o ya usado.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(parameters=[
        OpenApiParameter('search', str, description='Busca en título y sinopsis'),
        OpenApiParameter('ordering', str, description='anio, -anio, titulo, duracion, promedio_puntuacion'),
    ]),
)
@extend_schema(tags=['Documentales'])
class DocumentalViewSet(NombreEnEspanolMixin, viewsets.ModelViewSet):
    """Catálogo National Geographic. Lectura pública; crear, editar y borrar
    requiere permisos de modelo (administrador)."""

    nombre = 'Documentales'

    serializer_class = DocumentalSerializer
    permission_classes = [EsAdminOSoloLectura]
    filterset_fields = ['tema', 'disponibilidad', 'clasificacion', 'anio']
    search_fields = ['titulo', 'sinopsis']
    ordering_fields = ['anio', 'titulo', 'duracion', 'promedio_puntuacion']
    ordering = ['titulo']

    def get_queryset(self):
        return Documental.objects.annotate(
            promedio_puntuacion=Avg('resenas__puntuacion'),
            total_resenas=Count('resenas', distinct=True),
        )

    @extend_schema(responses=ResenaSerializer(many=True))
    @action(detail=True, methods=['get'], pagination_class=None, name='Reseñas del documental')
    def resenas(self, request, pk=None):
        """Reseñas de un documental."""
        resenas = self.get_object().resenas.select_related('usuario', 'documental').order_by('-fecha')
        return Response(ResenaSerializer(resenas, many=True, context={'request': request}).data)


@extend_schema(tags=['Reseñas'])
class ResenaViewSet(NombreEnEspanolMixin, viewsets.ModelViewSet):
    """Reseñas. Cualquiera las lee; para publicar hay que iniciar sesión.
    Editar o borrar: solo el autor (permiso de Guardian sobre la reseña)."""

    nombre = 'Reseñas'

    serializer_class = ResenaSerializer
    permission_classes = [ResenaPermiso]
    filterset_fields = ['documental', 'puntuacion', 'destacado']
    ordering_fields = ['fecha', 'puntuacion']
    ordering = ['-fecha']
    queryset = Resena.objects.select_related('usuario', 'documental')

    def perform_create(self, serializer):
        # Los permisos de Guardian se asignan en api/signals.py
        serializer.save(usuario=self.request.user)

    @extend_schema(responses=ResenaSerializer(many=True))
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated], name='Mis reseñas editables')
    def mias(self, request):
        """Reseñas que el usuario puede editar, según Django Guardian."""
        resenas = get_objects_for_user(
            request.user, 'documentales.change_resena', klass=self.get_queryset(),
            accept_global_perms=False,
        ).order_by('-fecha')
        pagina = self.paginate_queryset(resenas)
        return self.get_paginated_response(self.get_serializer(pagina, many=True).data)


# ---------------------------------------------------------------------------
# Call center
# ---------------------------------------------------------------------------
@extend_schema(tags=['Call center'])
class ConsultaViewSet(NombreEnEspanolMixin, viewsets.ModelViewSet):
    """Consultas (tickets) del call center.

    - Cliente: ve y edita solo sus consultas (Guardian: view/change/delete
      sobre cada consulta que crea).
    - Administrador o técnico: ve todas y puede cambiar Estado y Prioridad.
    - Integración: cada consulta puede apuntar a un documental y trae el
      enlace a su ficha.
    """

    nombre = 'Consultas del call center'

    permission_classes = [PermisoObjetoGuardian]
    lookup_field = 'idPregunta'  # la clave primaria del modelo se llama así
    filterset_fields = ['Estado', 'Prioridad', 'Categoria', 'Documental']
    search_fields = ['Titulo', 'Pregunta']
    ordering_fields = ['Fecha_creacion', 'Prioridad', 'Estado']
    ordering = ['-Fecha_creacion']

    def get_serializer_class(self):
        if es_personal(self.request.user):
            return ConsultaPersonalSerializer
        return ConsultaSerializer

    def get_queryset(self):
        base = Preguntas.objects.select_related('Usuario', 'Documental').annotate(
            total_respuestas=Count('respuesta')
        )
        user = self.request.user
        if not user.is_authenticated:
            return base.none()
        if es_personal(user):
            return base
        # Django Guardian: solo las consultas sobre las que el usuario tiene 'view'
        return get_objects_for_user(user, 'online.view_preguntas', klass=base, accept_global_perms=False)

    def perform_create(self, serializer):
        usuario = self.request.user
        # Beneficio de la suscripción pagada con Webpay: prioridad alta
        prioridad = 'alta' if tiene_suscripcion_activa(usuario) else 'media'
        serializer.save(Usuario=usuario, Fecha_creacion=timezone.now(), Estado='abierto', Prioridad=prioridad)

    @extend_schema(methods=['get'], responses=RespuestaSerializer(many=True))
    @extend_schema(methods=['post'], request=RespuestaSerializer, responses=RespuestaSerializer)
    @action(detail=True, methods=['get', 'post'], name='Conversación de la consulta')
    def respuestas(self, request, idPregunta=None):
        """GET: conversación de la consulta. POST: agregar una respuesta."""
        consulta = self.get_object()  # valida el permiso de Guardian 'view'
        if request.method == 'GET':
            respuestas = Respuesta.objects.filter(id_Pregunta=consulta).select_related('Usuario').order_by('FechaHora')
            return Response(RespuestaSerializer(respuestas, many=True).data)

        serializer = RespuestaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(id_Pregunta=consulta, Usuario=request.user, FechaHora=timezone.now())
        # Cuando responde el personal, la consulta pasa a "en proceso"
        if es_personal(request.user) and consulta.Estado == 'abierto':
            consulta.Estado = 'en_proceso'
            consulta.save(update_fields=['Estado'])
        return Response(serializer.data, status=status.HTTP_201_CREATED)


@extend_schema(tags=['Usuarios'])
class UsuarioViewSet(NombreEnEspanolMixin, viewsets.ReadOnlyModelViewSet):
    """Listado de usuarios, solo para el personal del call center."""

    nombre = 'Usuarios'

    serializer_class = UsuarioSerializer
    permission_classes = [SoloPersonal]
    queryset = Usuario.objects.all().order_by('id')
    filterset_fields = ['perfil', 'tema_favorito']
    search_fields = ['usuario', 'correo', 'nombre', 'apellido']


# ---------------------------------------------------------------------------
# Integración externa: Webpay Plus
# ---------------------------------------------------------------------------
@extend_schema(tags=['Pagos Webpay'])
class PagoViewSet(NombreEnEspanolMixin, viewsets.ReadOnlyModelViewSet):
    """Pagos de suscripción. Cada usuario ve solo los suyos (Guardian)."""

    nombre = 'Pagos Webpay'

    serializer_class = PagoSerializer
    permission_classes = [PermisoObjetoGuardian]
    filterset_fields = ['estado', 'plan']

    def get_queryset(self):
        user = self.request.user
        base = Pago.objects.select_related('usuario')
        if not user.is_authenticated:
            return base.none()
        if user.admin:
            return base
        return get_objects_for_user(user, 'pagos.view_pago', klass=base, accept_global_perms=False)

    @extend_schema(responses={200: {'type': 'array', 'items': {'type': 'object'}}})
    @action(detail=False, methods=['get'], permission_classes=[permissions.AllowAny], pagination_class=None, name='Planes de suscripción')
    def planes(self, request):
        """Planes de suscripción disponibles."""
        return Response([
            {'plan': codigo, 'nombre': nombre, 'monto': monto, 'dias': dias}
            for codigo, (nombre, monto, dias) in Pago.PLANES.items()
        ])

    @extend_schema(request=IniciarPagoSerializer, responses={201: PagoIniciadoSerializer, 502: None})
    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated], name='Iniciar pago con Webpay')
    def iniciar(self, request):
        """Crea la transacción en Webpay Plus y devuelve la URL de pago."""
        datos = IniciarPagoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        try:
            pago = webpay.iniciar_pago(request.user, datos.validated_data['plan'], url_retorno(request))
        except webpay.ErrorWebpay as error:
            return Response({'detail': str(error)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({
            'pago': PagoSerializer(pago).data,
            'url_webpay': pago.url_webpay,
            'token': pago.token,
            'abrir_en_navegador': request.build_absolute_uri(reverse('webpay_ir', args=[pago.token])),
        }, status=status.HTTP_201_CREATED)
