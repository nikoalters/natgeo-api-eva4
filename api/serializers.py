"""Serializers: convierten los modelos a JSON y validan los datos que llegan
(PPT 3: "los serializers nos permiten convertir estructuras de datos de
Python a JSON y también el proceso inverso")."""

from datetime import datetime

from django.contrib.auth.password_validation import validate_password
from django.urls import reverse
from rest_framework import serializers

from documentales.models import Documental, Resena
from online.models import Preguntas, Respuesta, Usuario
from pagos.models import Pago, suscripcion_vigente_hasta, tiene_suscripcion_activa


def url_absoluta(serializer, nombre, *args):
    """Arma una URL completa (http://.../) si hay request en el contexto."""
    ruta = reverse(nombre, args=args)
    request = serializer.context.get('request')
    return request.build_absolute_uri(ruta) if request else ruta


# ---------------------------------------------------------------------------
# Usuarios y autenticación
# ---------------------------------------------------------------------------
class UsuarioSerializer(serializers.ModelSerializer):
    rol = serializers.SerializerMethodField()
    suscripcion_activa = serializers.SerializerMethodField()
    suscripcion_vigente_hasta = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            'id', 'usuario', 'correo', 'nombre', 'apellido', 'perfil',
            'tema_favorito', 'rol', 'suscripcion_activa', 'suscripcion_vigente_hasta',
        ]
        read_only_fields = ['id', 'usuario', 'rol']

    def get_rol(self, obj) -> str:
        if obj.admin:
            return 'administrador'
        if obj.tecnico:
            return 'tecnico'
        return 'cliente'

    def get_suscripcion_activa(self, obj) -> bool:
        return tiene_suscripcion_activa(obj)

    def get_suscripcion_vigente_hasta(self, obj) -> datetime | None:
        return suscripcion_vigente_hasta(obj)


class RegistroSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})

    class Meta:
        model = Usuario
        fields = ['usuario', 'correo', 'password', 'nombre', 'apellido', 'perfil', 'tema_favorito']

    def validate(self, attrs):
        # Usa los mismos validadores de contraseña de settings.py
        validate_password(attrs['password'], Usuario(usuario=attrs.get('usuario'), correo=attrs.get('correo')))
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        return Usuario.objects.create_user(password=password, **validated_data)


# ---------------------------------------------------------------------------
# Catálogo de documentales
# ---------------------------------------------------------------------------
class DocumentalSerializer(serializers.ModelSerializer):
    tema_nombre = serializers.CharField(source='get_tema_display', read_only=True)
    disponibilidad_nombre = serializers.CharField(source='get_disponibilidad_display', read_only=True)
    promedio_puntuacion = serializers.FloatField(read_only=True)
    total_resenas = serializers.IntegerField(read_only=True)
    url_ficha = serializers.SerializerMethodField(help_text='Ficha en el sitio web')

    class Meta:
        model = Documental
        fields = [
            'id', 'titulo', 'tema', 'tema_nombre', 'clasificacion', 'duracion', 'anio',
            'sinopsis', 'disponibilidad', 'disponibilidad_nombre', 'imagen',
            'promedio_puntuacion', 'total_resenas', 'url_ficha',
        ]

    def get_url_ficha(self, obj) -> str:
        return url_absoluta(self, 'documental_detalle', obj.id)


class DocumentalResumenSerializer(serializers.ModelSerializer):
    """Versión corta para incrustar dentro de una consulta."""
    url_ficha = serializers.SerializerMethodField()
    url_api = serializers.SerializerMethodField()

    class Meta:
        model = Documental
        fields = ['id', 'titulo', 'disponibilidad', 'url_ficha', 'url_api']

    def get_url_ficha(self, obj) -> str:
        return url_absoluta(self, 'documental_detalle', obj.id)

    def get_url_api(self, obj) -> str:
        return url_absoluta(self, 'documentales-detail', obj.id)


class ResenaSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source='usuario.usuario', read_only=True)
    documental_titulo = serializers.CharField(source='documental.titulo', read_only=True)

    class Meta:
        model = Resena
        fields = [
            'id', 'documental', 'documental_titulo', 'usuario', 'puntuacion',
            'destacado', 'comentario', 'fecha',
        ]
        read_only_fields = ['id', 'usuario', 'fecha']

    def validate(self, attrs):
        # Regla de la API: una reseña por usuario y documental
        request = self.context['request']
        documental = attrs.get('documental') or getattr(self.instance, 'documental', None)
        repetida = Resena.objects.filter(documental=documental, usuario=request.user)
        if self.instance:
            repetida = repetida.exclude(pk=self.instance.pk)
        if repetida.exists():
            raise serializers.ValidationError('Ya publicaste una reseña para este documental.')
        return attrs


# ---------------------------------------------------------------------------
# Call center: consultas (tickets) y respuestas
# ---------------------------------------------------------------------------
class RespuestaSerializer(serializers.ModelSerializer):
    autor = serializers.CharField(source='Usuario.usuario', read_only=True)
    es_personal = serializers.SerializerMethodField()

    class Meta:
        model = Respuesta
        fields = ['idRespuesta', 'Respuesta', 'autor', 'es_personal', 'FechaHora']
        read_only_fields = ['idRespuesta', 'autor', 'es_personal', 'FechaHora']

    def get_es_personal(self, obj) -> bool:
        return bool(obj.Usuario.admin or obj.Usuario.tecnico)


class ConsultaSerializer(serializers.ModelSerializer):
    """Consulta (ticket) del cliente. Estado y Prioridad los maneja el
    personal; el cliente solo escribe Titulo, Pregunta, Categoria y Documental."""

    cliente = serializers.CharField(source='Usuario.usuario', read_only=True)
    documental_info = DocumentalResumenSerializer(source='Documental', read_only=True)
    total_respuestas = serializers.IntegerField(read_only=True)
    url_web = serializers.SerializerMethodField()

    class Meta:
        model = Preguntas
        fields = [
            'idPregunta', 'Titulo', 'Pregunta', 'Categoria', 'Estado', 'Prioridad',
            'Documental', 'documental_info', 'cliente', 'Fecha_creacion',
            'total_respuestas', 'url_web',
        ]
        read_only_fields = ['idPregunta', 'Estado', 'Prioridad', 'cliente', 'Fecha_creacion']
        extra_kwargs = {
            'Documental': {'help_text': 'ID del documental sobre el que se consulta (opcional)'},
            'Categoria': {'help_text': 'contenido, educativo, acceso_digital u otros'},
        }

    def validate_Categoria(self, value):
        permitidas = [codigo for codigo, _ in Preguntas.CATEGORIAS_NATGEO]
        if value not in permitidas:
            raise serializers.ValidationError(f'Use una de: {", ".join(permitidas)}')
        return value

    def get_url_web(self, obj) -> str:
        return url_absoluta(self, 'respuestas', obj.Usuario_id, obj.idPregunta)


class ConsultaPersonalSerializer(ConsultaSerializer):
    """El personal además puede cambiar Estado y Prioridad."""

    class Meta(ConsultaSerializer.Meta):
        read_only_fields = ['idPregunta', 'cliente', 'Fecha_creacion']


# ---------------------------------------------------------------------------
# Pagos con Webpay Plus
# ---------------------------------------------------------------------------
class PagoSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source='usuario.usuario', read_only=True)
    plan_nombre = serializers.CharField(source='nombre_plan', read_only=True)
    estado_nombre = serializers.CharField(source='get_estado_display', read_only=True)

    class Meta:
        model = Pago
        fields = [
            'id', 'usuario', 'plan', 'plan_nombre', 'monto', 'estado', 'estado_nombre',
            'orden_compra', 'codigo_autorizacion', 'tipo_pago', 'cuotas',
            'ultimos_digitos', 'creado', 'vigente_hasta',
        ]
        read_only_fields = fields


class IniciarPagoSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=Pago.PLAN_OPCIONES)


class PagoIniciadoSerializer(serializers.Serializer):
    pago = PagoSerializer()
    url_webpay = serializers.URLField(help_text='Formulario de Transbank (enviar token_ws por POST)')
    token = serializers.CharField()
    abrir_en_navegador = serializers.URLField(help_text='Enlace listo para abrir en el navegador')
