from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib.auth import logout
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib import messages
from online.forms import RegisterForm, LoginForm, PreguntasForm, RespuestaForm, PerfilForm
from django.views.generic import CreateView, FormView
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from online.models import Preguntas, Usuario, Respuesta
from online.ia_utils import AsistenteIA
from online.recomendaciones_ia import RecomendadorIA
from documentales.models import Documental
from pagos.models import tiene_suscripcion_activa

# Vista para la página principal
def Index(request):
    """
    Página principal del sitio
    """
    from django.db.models import Avg, Count
    from documentales.models import Resena

    # Documentales mejor evaluados para la portada (los sin reseñas al final)
    destacados = (
        Documental.objects.filter(disponibilidad='disponible')
        .annotate(promedio=Avg('resenas__puntuacion'), total=Count('resenas'))
        .order_by('-total', '-promedio', 'titulo')[:3]
    )
    return render(request, "index.html", {
        'destacados': destacados,
        'total_documentales': Documental.objects.count(),
        'total_temas': len(Documental.TEMA_OPCIONES),
        'total_resenas': Resena.objects.count(),
    })

# Vista para logout personalizada
@require_POST
def logout_view(request):
    """
    Vista personalizada para logout
    """
    logout(request)
    return redirect('Login')

# Vista de inicio de usuario
@login_required
def Inicio(request, id):
    """
    Vista del panel de usuario
    """
    try:
        User = Usuario.objects.get(id=id)
        if request.user.id != User.id:
            return redirect('/Inicio/' + str(request.user.id) + '/')
        # Historial: solo las consultas del propio cliente
        preguntas = Preguntas.objects.filter(Usuario=User).select_related('Documental').order_by('-Fecha_creacion')
        now = timezone.now()
        inicial = {'Usuario': id, 'Fecha_creacion': now}

        # Integración: si viene desde la ficha (?documental=ID), se precarga el formulario
        documental_id = request.GET.get('documental', '')
        if documental_id.isdigit():
            documental = Documental.objects.filter(id=documental_id).first()
            if documental:
                inicial['Documental'] = documental.id
                inicial['Titulo'] = f'Consulta sobre {documental.titulo}'[:60]
                inicial['Categoria'] = 'contenido'
        form = PreguntasForm(initial=inicial)

        # Asistente virtual: respuesta automática + consultas similares del mismo cliente
        sugerencias_ia = None
        buscar_ayuda = request.GET.get('buscar_ayuda', '').strip()
        if buscar_ayuda:
            sugerencias_ia = {
                'consulta_original': buscar_ayuda,
                'respuesta_automatica': AsistenteIA().generar_respuesta_automatica(buscar_ayuda),
                'recomendaciones': RecomendadorIA().recomendar_respuestas_similares(buscar_ayuda, usuario=User),
            }

        if request.method == "POST":
            form = PreguntasForm(request.POST)
            if form.is_valid():
                pregunta = form.save(commit=False)
                pregunta.Usuario = User
                pregunta.Fecha_creacion = now
                pregunta.Estado = 'abierto'  # toda consulta nueva parte abierta
                # Evaluación 4: los suscriptores (pago con Webpay) tienen prioridad alta
                if tiene_suscripcion_activa(User):
                    pregunta.Prioridad = 'alta'
                pregunta.save()
                return redirect('/Inicio/' + str(id) + '/')

        # Perfil personalizado: documentales del tema favorito del cliente
        recomendados = []
        if User.tema_favorito:
            recomendados = Documental.objects.filter(tema=User.tema_favorito).order_by('titulo')[:3]

        return render(request, "inicio.html", {
            "Preguntas": preguntas,
            "form": form,
            "id": id,
            "sugerencias_ia": sugerencias_ia,
            "recomendados": recomendados,
        })
    except Usuario.DoesNotExist:
        return redirect('/')

# Vista para que el cliente edite su perfil National Geographic
@login_required
def MiPerfil(request):
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Perfil actualizado.")
        return redirect('/Inicio/' + str(request.user.id) + '/')
    return render(request, "perfil.html", {"form": form})

# Vista de respuestas
@login_required
def ViewRespuestas(request, idUser, idPregunta):
    """
    Vista para ver y responder preguntas
    """
    try:
        pregunta = Preguntas.objects.get(idPregunta=idPregunta)
        if not (
            request.user.id == pregunta.Usuario_id
            or request.user.admin
            or request.user.tecnico
        ):
            return redirect('/Inicio/' + str(request.user.id) + '/')

        now = timezone.now()
        MostrarRespuestas = Respuesta.objects.filter(id_Pregunta=pregunta)

        form = RespuestaForm(initial={
            'id_Pregunta': idPregunta,
            'Usuario': request.user.id,
            'FechaHora': now
        })

        if request.method == "POST":
            form = RespuestaForm(request.POST)
            if form.is_valid():
                respuesta = form.save(commit=False)
                respuesta.id_Pregunta = pregunta
                respuesta.Usuario = request.user
                respuesta.FechaHora = now
                respuesta.save()
                return redirect('/Respuesta/' + str(idUser) + '/' + str(idPregunta) + '/')

        return render(request, "Respuestas.html", {
            "Pregunta": pregunta,
            "form": form,
            "Respuestas": MostrarRespuestas
        })
    except Preguntas.DoesNotExist:
        return redirect('/')

# Vistas basadas en clases
class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = 'register.html'
    success_url = '/'

    def form_valid(self, form):
        request = self.request
        user = form.save()
        # Con Guardian hay dos backends de autenticación: se indica cuál usar
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        if user.admin:
            return redirect('/Administracion/')
        return redirect('/Inicio/' + str(user.id) + '/')

class LoginView(FormView):
    form_class = LoginForm
    template_name = 'login.html'
    success_url = '/'

    def form_valid(self, form):
        request = self.request
        usuario = form.cleaned_data.get("Usuario")
        password = form.cleaned_data.get("password")
        remember_me = form.cleaned_data['remember_me']

        user = authenticate(request, username=usuario, password=password)
        if user is not None:
            login(request, user)
            if not remember_me:
                request.session.set_expiry(0)
            if user.admin or user.tecnico:
                return redirect('/Administracion/')
            return redirect('/Inicio/' + str(user.id) + '/')
        form.add_error(None, "Usuario o contraseña incorrectos.")
        return super().form_invalid(form)