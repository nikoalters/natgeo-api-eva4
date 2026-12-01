from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from online.models import Preguntas
from .forms import DocumentalForm, ResenaForm
from .models import Documental


def crear_documentales_predeterminados():
    # Igual que crear_peliculas_predeterminadas() del profesor:
    # carga un catálogo inicial cuando la tabla está vacía.
    # Duraciones aproximadas; la disponibilidad es simulada para la demo.
    datos = [
        ('Free Solo', 'exploracion', 'TE+7', 100, 2018, 'disponible',
         'Alex Honnold intenta escalar sin cuerdas El Capitán, en el Parque Nacional Yosemite.'),
        ('Jane', 'naturaleza', 'TE', 90, 2017, 'disponible',
         'La vida de Jane Goodall y sus estudios pioneros sobre los chimpancés en Tanzania.'),
        ('The Rescue', 'exploracion', 'TE+7', 107, 2021, 'disponible',
         'El rescate de un equipo de fútbol juvenil atrapado en una cueva inundada en Tailandia.'),
        ('Fire of Love', 'ciencia', 'TE+7', 93, 2022, 'disponible',
         'Katia y Maurice Krafft dedicaron su vida a estudiar y filmar volcanes activos.'),
        ('Secrets of the Whales', 'oceanos', 'TE', 180, 2021, 'disponible',
         'Serie que muestra la cultura, el lenguaje y la vida familiar de las ballenas.'),
        ('Limitless', 'ciencia', 'TE+7', 270, 2022, 'proximamente',
         'Serie sobre la ciencia de la longevidad y los límites del cuerpo humano.'),
        ('Explorer: The Last Tepui', 'exploracion', 'TE+7', 90, 2022, 'no_disponible',
         'Una expedición escala un tepui de Guyana en busca de especies nunca descritas.'),
        ('Cosmos: A Spacetime Odyssey', 'historia', 'TE', 570, 2014, 'disponible',
         'Serie que recorre la historia del universo y de los descubrimientos científicos.'),
    ]
    for titulo, tema, clasificacion, duracion, anio, disponibilidad, sinopsis in datos:
        Documental.objects.get_or_create(titulo=titulo, defaults={
            'tema': tema, 'clasificacion': clasificacion, 'duracion': duracion,
            'anio': anio, 'disponibilidad': disponibilidad, 'sinopsis': sinopsis,
        })


def es_personal(user):
    """Administradores y técnicos atienden consultas."""
    return user.is_authenticated and (user.admin or user.tecnico)


def lista_documentales(request):
    if Documental.objects.count() == 0:
        crear_documentales_predeterminados()

    documentales = Documental.objects.all().order_by('titulo')

    # Búsqueda y filtros (vienen por GET desde el formulario de la lista)
    buscar = request.GET.get('q', '').strip()
    tema = request.GET.get('tema', '')
    disponibilidad = request.GET.get('disponibilidad', '')

    if buscar:
        documentales = documentales.filter(Q(titulo__icontains=buscar) | Q(sinopsis__icontains=buscar))
    if tema:
        documentales = documentales.filter(tema=tema)
    if disponibilidad:
        documentales = documentales.filter(disponibilidad=disponibilidad)

    return render(request, 'documentales/lista.html', {
        'documentales': documentales,
        'buscar': buscar,
        'tema': tema,
        'disponibilidad': disponibilidad,
        'temas': Documental.TEMA_OPCIONES,
        'disponibilidades': Documental.DISPONIBILIDAD_OPCIONES,
    })


def detalle_documental(request, id):
    documental = get_object_or_404(Documental, id=id)
    form = ResenaForm()

    # Publicar una reseña (solo usuarios con sesión iniciada)
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('Login')
        form = ResenaForm(request.POST)
        if form.is_valid():
            resena = form.save(commit=False)
            resena.documental = documental
            resena.usuario = request.user
            resena.save()
            messages.success(request, '¡Gracias por tu reseña!')
            return redirect('documental_detalle', id=documental.id)

    # Historial de consultas sobre este documental:
    # el cliente ve solo las suyas; administradores y técnicos ven todas.
    if es_personal(request.user):
        consultas = documental.consultas.all()
    elif request.user.is_authenticated:
        consultas = documental.consultas.filter(Usuario=request.user)
    else:
        consultas = Preguntas.objects.none()

    return render(request, 'documentales/detalle.html', {
        'documental': documental,
        'resenas': documental.resenas.select_related('usuario').order_by('-fecha'),
        'promedio': documental.resenas.aggregate(Avg('puntuacion'))['puntuacion__avg'],
        'form': form,
        'consultas': consultas.order_by('-Fecha_creacion'),
    })


# ----- CRUD del catálogo: solo administradores -----

@login_required
def agregar_documental(request):
    if not request.user.admin:
        return redirect('documentales_lista')
    form = DocumentalForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        documental = form.save()
        messages.success(request, 'Documental agregado.')
        return redirect('documental_detalle', id=documental.id)
    return render(request, 'documentales/form.html', {'form': form, 'titulo': 'Agregar documental'})


@login_required
def editar_documental(request, id):
    if not request.user.admin:
        return redirect('documentales_lista')
    documental = get_object_or_404(Documental, id=id)
    form = DocumentalForm(request.POST or None, request.FILES or None, instance=documental)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Documental actualizado.')
        return redirect('documental_detalle', id=documental.id)
    return render(request, 'documentales/form.html', {'form': form, 'titulo': 'Editar documental'})


@login_required
@require_POST
def eliminar_documental(request, id):
    if not request.user.admin:
        return redirect('documentales_lista')
    documental = get_object_or_404(Documental, id=id)
    # Las consultas relacionadas NO se borran: su campo Documental queda vacío.
    documental.delete()
    messages.success(request, f'Se eliminó {documental.titulo}.')
    return redirect('documentales_lista')
