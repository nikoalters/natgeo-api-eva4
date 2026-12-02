"""Guía de la API (/api/guia/): documentación visual de los endpoints."""

from django.db.models import Avg
from django.shortcuts import render

from documentales.models import Documental, Resena
from online.models import Preguntas
from pagos.models import Pago

# Niveles de acceso que se muestran como etiquetas en la guía
PUBLICO = ('publico', 'Público')
TOKEN = ('token', 'Con token')
DUENO = ('dueno', 'Dueño (Guardian)')
ADMIN = ('admin', 'Administrador')
PERSONAL = ('personal', 'Admin o técnico')

# Grupos de endpoints: (título, ícono, descripción, [(método, ruta, acceso, descripción)])
GRUPOS = [
    ('Autenticación JWT', 'fa-key', 'Simple JWT: token de acceso (60 min) y refresh (1 día, rota en cada uso).', [
        ('POST', 'auth/registro/', PUBLICO, 'Crea una cuenta de cliente y devuelve sus tokens'),
        ('POST', 'auth/token/', PUBLICO, 'Login: entrega access y refresh'),
        ('POST', 'auth/token/refresh/', PUBLICO, 'Renueva el access con el refresh'),
        ('POST', 'auth/token/verify/', PUBLICO, 'Verifica si un token es válido'),
        ('POST', 'auth/logout/', TOKEN, 'Invalida el refresh (lista negra)'),
        ('GET', 'auth/perfil/', TOKEN, 'Mis datos y estado de mi suscripción'),
        ('PATCH', 'auth/perfil/', TOKEN, 'Edita mi perfil'),
    ]),
    ('Documentales', 'fa-film', 'Catálogo National Geographic con filtros, búsqueda, orden y promedio de reseñas.', [
        ('GET', 'documentales/', PUBLICO, 'Lista · ?tema= ?disponibilidad= ?search= ?ordering=-anio'),
        ('GET', 'documentales/{id}/', PUBLICO, 'Detalle con enlace a su ficha web'),
        ('GET', 'documentales/{id}/resenas/', PUBLICO, 'Reseñas del documental'),
        ('POST', 'documentales/', ADMIN, 'Agrega un documental'),
        ('PUT', 'documentales/{id}/', ADMIN, 'Reemplaza un documental'),
        ('PATCH', 'documentales/{id}/', ADMIN, 'Modifica campos'),
        ('DELETE', 'documentales/{id}/', ADMIN, 'Elimina un documental'),
    ]),
    ('Reseñas', 'fa-star', 'Cualquiera las lee. Solo su autor puede editarlas o borrarlas (permiso de Guardian sobre esa reseña).', [
        ('GET', 'resenas/', PUBLICO, 'Lista · ?documental= ?puntuacion='),
        ('POST', 'resenas/', TOKEN, 'Publica una reseña (una por documental)'),
        ('GET', 'resenas/mias/', TOKEN, 'Reseñas que puedo editar'),
        ('PATCH', 'resenas/{id}/', DUENO, 'Edita mi reseña · otro usuario recibe 403'),
        ('DELETE', 'resenas/{id}/', DUENO, 'Borra mi reseña'),
    ]),
    ('Call center', 'fa-headset', 'Consultas (tickets) integradas con el catálogo. El cliente solo ve las suyas; el personal ve todas.', [
        ('GET', 'consultas/', TOKEN, 'Mis consultas · ?Estado= ?Prioridad= ?Categoria='),
        ('POST', 'consultas/', TOKEN, 'Crea una consulta, opcionalmente sobre un documental'),
        ('GET', 'consultas/{id}/', DUENO, 'Detalle con enlace a la ficha del documental'),
        ('PATCH', 'consultas/{id}/', DUENO, 'Edita · Estado y Prioridad solo el personal'),
        ('DELETE', 'consultas/{id}/', DUENO, 'Elimina la consulta'),
        ('GET', 'consultas/{id}/respuestas/', DUENO, 'Conversación'),
        ('POST', 'consultas/{id}/respuestas/', DUENO, 'Responde · si responde el personal pasa a "en proceso"'),
        ('GET', 'usuarios/', PERSONAL, 'Listado de usuarios'),
    ]),
    ('Pagos Webpay Plus', 'fa-credit-card', 'Suscripción Explorador pagada con Transbank (ambiente de integración, sin dinero real).', [
        ('GET', 'pagos/planes/', PUBLICO, 'Planes y precios'),
        ('POST', 'pagos/iniciar/', TOKEN, 'Crea la transacción y entrega la URL de pago'),
        ('GET', 'pagos/', DUENO, 'Mis pagos (el admin ve todos)'),
        ('GET', 'pagos/{id}/', DUENO, 'Detalle de un pago'),
    ]),
]


def guia(request):
    base = request.build_absolute_uri('/api/')
    # Ejemplo real para la terminal de la portada
    ejemplo = (
        Documental.objects.filter(tema='oceanos').annotate(promedio=Avg('resenas__puntuacion')).first()
        or Documental.objects.annotate(promedio=Avg('resenas__puntuacion')).first()
    )
    total_endpoints = sum(len(endpoints) for _, _, _, endpoints in GRUPOS)
    return render(request, 'api/guia.html', {
        'base': base,
        'ejemplo': ejemplo,
        'grupos': GRUPOS,
        'stats': [
            ('fa-plug', total_endpoints, 'endpoints'),
            ('fa-film', Documental.objects.count(), 'documentales'),
            ('fa-star', Resena.objects.count(), 'reseñas'),
            ('fa-headset', Preguntas.objects.count(), 'consultas'),
            ('fa-credit-card', Pago.objects.filter(estado='autorizado').count(), 'pagos aprobados'),
        ],
        'planes': [
            {'codigo': codigo, 'nombre': nombre, 'monto': monto, 'dias': dias}
            for codigo, (nombre, monto, dias) in Pago.PLANES.items()
        ],
    })
