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

    # Fotos de Unsplash (licencia libre) para los documentales del catálogo
    # inicial. Un documental nuevo sin imagen usa la foto de su tema.
    FOTOS_DOCUMENTAL = {
        'Free Solo': 'photo-1579939729609-f2fd082a6311',
        'Jane': 'photo-1782664485979-d1489233df93',
        'The Rescue': 'photo-1682687982167-d7fb3ed8541d',
        'Fire of Love': 'photo-1580250642511-1660fe42ad58',
        'Secrets of the Whales': 'photo-1568430462989-44163eb1752f',
        'Limitless': 'photo-1530143311094-34d807799e8f',
        'Explorer: The Last Tepui': 'photo-1459979646748-4cf050f35088',
        'Cosmos: A Spacetime Odyssey': 'photo-1464802686167-b939a6910659',
    }
    FOTOS_TEMA = {
        'naturaleza': 'photo-1583470790878-4f4f3811a01f',
        'ciencia': 'photo-1580250642511-1660fe42ad58',
        'exploracion': 'photo-1604223190546-a43e4c7f29d7',
        'oceanos': 'photo-1546026423-cc4642628d2b',
        'historia': 'photo-1464802686167-b939a6910659',
    }

    def foto(self, ancho=900):
        """URL de la imagen: la subida por el admin o una foto de Unsplash."""
        if self.imagen:
            return self.imagen.url
        foto = self.FOTOS_DOCUMENTAL.get(self.titulo) or self.FOTOS_TEMA.get(self.tema)
        if not foto:
            return ''
        return f'https://images.unsplash.com/{foto}?auto=format&fit=crop&w={ancho}&q=70'

    @property
    def foto_tarjeta(self):
        return self.foto(700)

    @property
    def foto_grande(self):
        return self.foto(1400)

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
