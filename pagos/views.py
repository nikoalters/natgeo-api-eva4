from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import webpay
from .models import Pago, suscripcion_vigente_hasta, tiene_suscripcion_activa


def url_retorno(request):
    """URL absoluta a la que Transbank devuelve al cliente después de pagar."""
    return request.build_absolute_uri(reverse('webpay_retorno'))


@login_required
def suscripcion(request):
    """Página con los planes y el historial de pagos del usuario."""
    mensual = Pago.PLANES['explorador_mensual'][1]
    planes = []
    for codigo, (nombre, monto, dias) in Pago.PLANES.items():
        # Ahorro del plan anual frente a pagar 12 meses
        ahorro = round(100 - monto * 100 / (mensual * 12)) if dias >= 365 else 0
        planes.append({'codigo': codigo, 'nombre': nombre, 'monto': monto, 'dias': dias, 'ahorro': ahorro})
    return render(request, 'pagos/suscripcion.html', {
        'planes': planes,
        'pagos': Pago.objects.filter(usuario=request.user),
        'activa': tiene_suscripcion_activa(request.user),
        'vigente_hasta': suscripcion_vigente_hasta(request.user),
    })


@login_required
@require_POST
def pagar(request):
    """Crea la transacción en Webpay y envía al usuario al formulario de pago."""
    plan = request.POST.get('plan', '')
    if plan not in Pago.PLANES:
        messages.error(request, 'Seleccione un plan válido.')
        return redirect('suscripcion')
    try:
        pago = webpay.iniciar_pago(request.user, plan, url_retorno(request))
    except webpay.ErrorWebpay as error:
        messages.error(request, str(error))
        return redirect('suscripcion')
    return render(request, 'pagos/redirigir.html', {'url': pago.url_webpay, 'token': pago.token})


def ir_a_webpay(request, token):
    """Puente para clientes de la API (Postman): abrir este enlace en el
    navegador envía el token al formulario de Webpay con un POST."""
    pago = get_object_or_404(Pago, token=token, estado='pendiente')
    return render(request, 'pagos/redirigir.html', {'url': pago.url_webpay, 'token': pago.token})


@csrf_exempt  # Transbank vuelve con un POST o GET desde su dominio
def retorno(request):
    """Return URL de Webpay Plus. Cubre los 4 casos que documenta Transbank."""
    datos = request.POST if request.method == 'POST' else request.GET
    token_ws = datos.get('token_ws')
    tbk_token = datos.get('TBK_TOKEN')
    tbk_orden = datos.get('TBK_ORDEN_COMPRA')

    pago = None
    if token_ws and not tbk_token:
        # 1) Flujo normal: confirmar (commit) la transacción
        try:
            pago = webpay.confirmar_pago(token_ws)
        except webpay.ErrorWebpay:
            pago = None
    elif tbk_orden:
        # 2) El usuario anuló, 3) se agotó el tiempo o 4) error en el formulario
        pago = webpay.anular_pago(tbk_orden)
        if pago is None and request.user.is_authenticated:
            # Ya estaba procesado: solo su dueño puede volver a ver el comprobante
            pago = Pago.objects.filter(orden_compra=tbk_orden, usuario=request.user).first()

    return render(request, 'pagos/resultado.html', {'pago': pago})
