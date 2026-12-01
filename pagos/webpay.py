"""Integración externa: Webpay Plus (Transbank, Chile).

Flujo de Webpay Plus:
1. crear:   el comercio crea la transacción y Transbank devuelve token + url.
2. pagar:   el navegador del cliente envía token_ws a esa url (formulario POST)
            y paga en el formulario de Transbank.
3. retorno: Transbank devuelve al cliente a nuestra return_url.
4. commit:  el comercio confirma la transacción con el token y recibe el
            resultado (AUTHORIZED o FAILED).

Sin variables de entorno se usa el ambiente de INTEGRACIÓN de Transbank con
sus credenciales públicas de prueba, por lo que no se cobra dinero real.
"""

import logging
import uuid

import requests

from django.conf import settings
from django.db import transaction as db_transaction
from guardian.shortcuts import assign_perm
from transbank.common.integration_api_keys import IntegrationApiKeys
from transbank.common.integration_commerce_codes import IntegrationCommerceCodes
from transbank.error.transbank_error import TransbankError
from transbank.webpay.webpay_plus.transaction import Transaction

from .models import Pago

logger = logging.getLogger(__name__)


class ErrorWebpay(Exception):
    """Error al comunicarse con Transbank."""


# Errores posibles: Transbank rechaza la petición o no hay conexión
ERRORES_TRANSBANK = (TransbankError, requests.RequestException)


def _transaccion():
    """Crea el cliente de Webpay Plus según el ambiente configurado."""
    if settings.WEBPAY_AMBIENTE == 'produccion':
        tx = Transaction.build_for_production(
            settings.WEBPAY_COMMERCE_CODE, settings.WEBPAY_API_KEY
        )
    else:
        tx = Transaction.build_for_integration(
            settings.WEBPAY_COMMERCE_CODE or IntegrationCommerceCodes.WEBPAY_PLUS,
            settings.WEBPAY_API_KEY or IntegrationApiKeys.WEBPAY,
        )
    # El SDK espera 600 s por defecto; Gunicorn corta a los 30 s.
    tx.options.timeout = 20
    return tx


def iniciar_pago(usuario, plan, return_url):
    """Registra el pago y crea la transacción en Transbank.

    Devuelve el Pago con su token y la url del formulario de Webpay.
    """
    if plan not in Pago.PLANES:
        raise ValueError('Plan no válido')

    monto = Pago.PLANES[plan][1]
    # Orden de compra única de máximo 26 caracteres (requisito de Transbank)
    orden = 'NG' + uuid.uuid4().hex[:20].upper()

    with db_transaction.atomic():
        pago = Pago.objects.create(
            usuario=usuario,
            plan=plan,
            monto=monto,
            orden_compra=orden,
            session_id=f'usuario-{usuario.pk}',
        )
        # Django Guardian: solo el dueño (y el admin) puede ver este pago
        assign_perm('pagos.view_pago', usuario, pago)

    try:
        respuesta = _transaccion().create(orden, pago.session_id, monto, return_url)
    except ERRORES_TRANSBANK as error:
        logger.warning('Webpay create falló: %s', error)
        pago.estado = 'error'
        pago.respuesta_transbank = {'error': str(error)}
        pago.save()
        raise ErrorWebpay('No se pudo iniciar el pago con Webpay.') from error

    pago.token = respuesta['token']
    pago.url_webpay = respuesta['url']
    pago.save(update_fields=['token', 'url_webpay', 'actualizado'])
    return pago


def confirmar_pago(token):
    """Hace el commit de la transacción y actualiza el Pago."""
    pago = Pago.objects.filter(token=token).first()
    if pago is None:
        raise ErrorWebpay('No existe un pago con ese token.')
    if pago.estado != 'pendiente':
        # Ya se confirmó antes (por ejemplo, el usuario recargó la página)
        return pago

    try:
        respuesta = _transaccion().commit(token)
    except ERRORES_TRANSBANK as error:
        logger.warning('Webpay commit falló: %s', error)
        pago.estado = 'error'
        pago.respuesta_transbank = {'error': str(error)}
        pago.save()
        return pago

    pago.respuesta_transbank = respuesta
    pago.codigo_respuesta = respuesta.get('response_code')
    pago.codigo_autorizacion = respuesta.get('authorization_code') or ''
    pago.tipo_pago = respuesta.get('payment_type_code') or ''
    pago.cuotas = respuesta.get('installments_number') or 0
    pago.ultimos_digitos = (respuesta.get('card_detail') or {}).get('card_number') or ''

    aprobado = (
        respuesta.get('status') == 'AUTHORIZED'
        and respuesta.get('response_code') == 0
        and respuesta.get('amount') == pago.monto
        and respuesta.get('buy_order') == pago.orden_compra
    )
    if aprobado:
        pago.marcar_autorizado()
    else:
        pago.estado = 'rechazado'
    pago.save()
    return pago


def anular_pago(orden_compra):
    """El usuario canceló en el formulario de Webpay o se agotó el tiempo."""
    pago = Pago.objects.filter(orden_compra=orden_compra, estado='pendiente').first()
    if pago:
        pago.estado = 'anulado'
        pago.save(update_fields=['estado', 'actualizado'])
    return pago
