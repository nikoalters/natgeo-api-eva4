from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from documentales.models import Documental

class UserManager(BaseUserManager):
    def create_user(self, correo, usuario, password=None, **extra_fields):
        """
        Crea y guarda un usuario con el correo, usuario y password dados.
        """
        if not correo:
            raise ValueError('El usuario debe tener un correo electrónico')
        if not usuario:
            raise ValueError('El usuario debe tener un nombre de usuario')

        user = self.model(
            correo=self.normalize_email(correo),
            usuario=usuario,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, correo, usuario, password=None, **extra_fields):
        """
        Crea y guarda un superusuario con el correo, usuario y password dados.
        """
        extra_fields.setdefault('admin', True)
        extra_fields.setdefault('activo', True)
        extra_fields.setdefault('tecnico', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('admin') is not True:
            raise ValueError('Superuser debe tener admin=True.')

        return self.create_user(correo, usuario, password, **extra_fields)

class Usuario(AbstractBaseUser, PermissionsMixin):
    # Evaluación 4: se agrega PermissionsMixin para que el usuario tenga grupos
    # y permisos, requisito de Django Guardian (permisos por objeto).
    nombre = models.CharField(
        verbose_name='Nombre',
        max_length=30,
        blank=True,
        null=True
    )
    apellido = models.CharField(
        verbose_name='Apellido',
        max_length=30,
        blank=True,
        null=True
    )
    rut = models.CharField(
        verbose_name='RUT',
        max_length=12,
        unique=True,
        blank=True,
        null=True
    )
    correo = models.EmailField(
        verbose_name='Correo electrónico',
        max_length=70,
        unique=True,
    )
    usuario = models.CharField(
        verbose_name='Usuario',
        max_length=50,
        unique=True,
    )
    fecha_nacimiento = models.DateField(
        verbose_name='Fecha de nacimiento',
        null=True,
        blank=True
    )
    activo = models.BooleanField(default=True)
    admin = models.BooleanField(default=False)
    tecnico = models.BooleanField(default=False)

    # Perfil de cliente National Geographic (pauta: "personalizar los perfiles
    # de clientes para reflejar usuarios potenciales del tema").
    PERFIL_OPCIONES = [
        ('aficionado', 'Aficionado/a a la naturaleza'),
        ('estudiante', 'Estudiante'),
        ('docente', 'Docente'),
        ('investigador', 'Investigador/a o explorador/a'),
    ]
    perfil = models.CharField(
        verbose_name='Tipo de cliente',
        max_length=20,
        choices=PERFIL_OPCIONES,
        default='aficionado',
    )
    # Usa los mismos temas del catálogo de documentales
    tema_favorito = models.CharField(
        verbose_name='Tema favorito',
        max_length=20,
        choices=Documental.TEMA_OPCIONES,
        blank=True,
    )

    USERNAME_FIELD = 'usuario'
    REQUIRED_FIELDS = ['correo']

    objects = UserManager()

    def get_full_name(self):
        return f"{self.nombre} {self.apellido}"

    def get_short_name(self):
        return self.usuario

    def has_perm(self, perm, obj=None):
        # El administrador del call center tiene todos los permisos.
        if self.is_active and self.admin:
            return True
        # El resto consulta los backends: ModelBackend (permisos globales) y
        # guardian.backends.ObjectPermissionBackend (permisos por objeto).
        return super().has_perm(perm, obj)

    def has_module_perms(self, app_label):
        if self.is_active and self.admin:
            return True
        return super().has_module_perms(app_label)

    @property
    def is_active(self):
        return self.activo

    @property
    def is_staff(self):
        return self.admin

    @property
    def is_admin(self):
        return self.admin

    def __str__(self):
        return self.usuario

class Preguntas(models.Model):
    # Opciones para los nuevos campos (valor guardado, texto que se muestra)
    ESTADO_OPCIONES = [
        ('abierto', 'Abierto'),
        ('en_proceso', 'En proceso'),
        ('resuelto', 'Resuelto'),
    ]
    PRIORIDAD_OPCIONES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
    ]
    # Se conservan los valores anteriores para no invalidar consultas antiguas
    # y se agregan las categorías de National Geographic.
    CATEGORIA_OPCIONES = [
        ('hardware', 'Hardware'),
        ('software', 'Software'),
        ('conexion', 'Conexión'),
        ('contenido', 'Contenido'),
        ('educativo', 'Educativo'),
        ('acceso_digital', 'Acceso digital'),
        ('otros', 'Otros'),
    ]
    # Categorías que se ofrecen en las consultas nuevas
    CATEGORIAS_NATGEO = [
        ('contenido', 'Contenido'),
        ('educativo', 'Educativo'),
        ('acceso_digital', 'Acceso digital'),
        ('otros', 'Otros'),
    ]

    idPregunta = models.AutoField(primary_key=True)
    Titulo = models.CharField(max_length=60)
    Pregunta = models.TextField()
    Fecha_creacion = models.DateTimeField()
    Usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    Estado = models.CharField(max_length=20, choices=ESTADO_OPCIONES, default='abierto')
    Prioridad = models.CharField(max_length=10, choices=PRIORIDAD_OPCIONES, default='media')
    Categoria = models.CharField(max_length=20, choices=CATEGORIA_OPCIONES, default='otros')
    # Integración con el catálogo: documental sobre el que trata la consulta.
    # Es opcional (null=True) para conservar las consultas que ya existían.
    # Si se borra el documental, la consulta se mantiene (SET_NULL).
    Documental = models.ForeignKey(
        'documentales.Documental',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='consultas',
    )

    def __str__(self):
        return f"{self.idPregunta} - {self.Titulo}"

class Respuesta(models.Model):
    idRespuesta = models.AutoField(primary_key=True)
    Respuesta = models.TextField(verbose_name='Respuesta')
    id_Pregunta = models.ForeignKey(Preguntas, on_delete=models.CASCADE)
    Usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    FechaHora = models.DateTimeField()

    def __str__(self):
        return f"{self.idRespuesta} - {self.Respuesta[:20]}"
