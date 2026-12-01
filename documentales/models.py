from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Documental(models.Model):
    # Adaptado del modelo Pelicula del profesor (backendeva3).
    # Se quitaron los campos de cine (sucursal, sala, hora, ticket).
    TEMA_OPCIONES = [
        ('naturaleza', 'Naturaleza'),
        ('ciencia', 'Ciencia'),
        ('exploracion', 'Exploración'),
        ('oceanos', 'Océanos'),
        ('historia', 'Historia'),
    ]
    CLASIFICACION_OPCIONES = [
        ('TE', 'TE'),
        ('TE+7', 'TE+7'),
        ('14+', '14+'),
        ('18+', '18+'),
    ]
    DISPONIBILIDAD_OPCIONES = [
        ('disponible', 'Disponible'),
        ('proximamente', 'Próximamente'),
        ('no_disponible', 'No disponible en la plataforma'),
    ]

    titulo = models.CharField(max_length=80)
    tema = models.CharField(max_length=20, choices=TEMA_OPCIONES)
    clasificacion = models.CharField(max_length=8, choices=CLASIFICACION_OPCIONES)
    duracion = models.PositiveIntegerField(help_text='Duración en minutos')
    anio = models.PositiveIntegerField(
        verbose_name='Año',
        validators=[MinValueValidator(1888), MaxValueValidator(2100)],
    )
    sinopsis = models.TextField(blank=True)
    disponibilidad = models.CharField(
        max_length=20, choices=DISPONIBILIDAD_OPCIONES, default='disponible'
    )
    imagen = models.ImageField(upload_to='documentales/', blank=True)

    # Ícono de Font Awesome que se muestra cuando no hay imagen
    ICONOS = {
        'naturaleza': 'fa-leaf',
        'ciencia': 'fa-flask',
        'exploracion': 'fa-mountain',
        'oceanos': 'fa-water',
        'historia': 'fa-landmark',
    }

    @property
    def icono(self):
        return self.ICONOS.get(self.tema, 'fa-globe-americas')

    def __str__(self):
        return self.titulo


class Resena(models.Model):
    # Reseñas de usuarios (tarea pedida en la pauta).
    PUNTUACION_OPCIONES = [(n, f'{n} / 5') for n in range(1, 6)]
    DESTACADO_OPCIONES = [
        ('fauna', 'La fauna'),
        ('paisajes', 'Los paisajes'),
        ('ciencia', 'La ciencia'),
        ('aventura', 'La aventura y exploración'),
    ]

    documental = models.ForeignKey(Documental, on_delete=models.CASCADE, related_name='resenas')
    usuario = models.ForeignKey('online.Usuario', on_delete=models.CASCADE)
    puntuacion = models.PositiveSmallIntegerField(choices=PUNTUACION_OPCIONES)
    destacado = models.CharField('Lo que más destacas', max_length=20, choices=DESTACADO_OPCIONES)
    comentario = models.TextField(max_length=300)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.documental} - {self.usuario} ({self.puntuacion})'
