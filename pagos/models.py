from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Pago(models.Model):
    """Pago de una suscripción National Geographic hecho con Webpay Plus.

    Cada intento de pago queda registrado aunque se rechace o se anule, para
    tener trazabilidad de lo que respondió Transbank.
    """

    # Planes de suscripción: código -> (nombre, precio en CLP, días de vigencia)
    PLANES = {
        'explorador_mensual': ('Explorador mensual', 4990, 30),
        'explorador_anual': ('Explorador anual', 49900, 365),
    }
    PLAN_OPCIONES = [(codigo, datos[0]) for codigo, datos in PLANES.items()]

    ESTADO_OPCIONES = [
        ('pendiente', 'Pendiente'),
        ('autorizado', 'Autorizado'),
        ('rechazado', 'Rechazado'),
        ('anulado', 'Anulado por el usuario'),
        ('error', 'Error'),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='pagos'
    )
    plan = models.CharField(max_length=30, choices=PLAN_OPCIONES)
    monto = models.PositiveIntegerField(help_text='Monto en pesos chilenos')
    estado = models.CharField(max_length=15, choices=ESTADO_OPCIONES, default='pendiente')

    # Datos de la transacción en Transbank
    orden_compra = models.CharField(max_length=26, unique=True)
    session_id = models.CharField(max_length=61)
    token = models.CharField(max_length=64, blank=True, db_index=True)
    url_webpay = models.URLField(blank=True, help_text='Formulario de pago de Transbank')
    codigo_autorizacion = models.CharField(max_length=10, blank=True)
    codigo_respuesta = models.IntegerField(null=True, blank=True)
    tipo_pago = models.CharField(max_length=5, blank=True, help_text='VD, VN, VC, SI, S2, NC, VP')
    cuotas = models.PositiveSmallIntegerField(default=0)
    ultimos_digitos = models.CharField(max_length=4, blank=True)
    respuesta_transbank = models.JSONField(null=True, blank=True)

    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)
    vigente_hasta = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-creado']

    def __str__(self):
        return f'{self.orden_compra} - {self.usuario} - {self.get_estado_display()}'

    TIPOS_PAGO = {
        'VD': 'Débito', 'VN': 'Crédito', 'VC': 'Crédito en cuotas',
        'SI': '3 cuotas sin interés', 'S2': '2 cuotas sin interés',
        'NC': 'Cuotas sin interés', 'VP': 'Prepago',
    }

    @property
    def tipo_pago_nombre(self):
        return self.TIPOS_PAGO.get(self.tipo_pago, self.tipo_pago)

    @property
    def nombre_plan(self):
        return self.PLANES[self.plan][0]

    def marcar_autorizado(self):
        """Activa la suscripción: suma los días del plan desde hoy o desde
        el término de la suscripción vigente (si todavía no vence)."""
        dias = self.PLANES[self.plan][2]
        actual = suscripcion_vigente_hasta(self.usuario)
        inicio = actual if actual and actual > timezone.now() else timezone.now()
        self.estado = 'autorizado'
        self.vigente_hasta = inicio + timedelta(days=dias)


def suscripcion_vigente_hasta(usuario):
    """Fecha de término de la suscripción del usuario, o None si no tiene."""
    if not usuario or not usuario.is_authenticated:
        return None
    pago = (
        Pago.objects.filter(usuario=usuario, estado='autorizado', vigente_hasta__isnull=False)
        .order_by('-vigente_hasta')
        .first()
    )
    return pago.vigente_hasta if pago else None


def tiene_suscripcion_activa(usuario):
    hasta = suscripcion_vigente_hasta(usuario)
    return bool(hasta and hasta > timezone.now())
