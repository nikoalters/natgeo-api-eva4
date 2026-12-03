import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

# Rutas del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIRS = os.path.join(BASE_DIR, 'templates')

# Configuración general (según PPT 4: deploy en Render)
# En Render existe la variable de entorno RENDER, así que allá DEBUG queda en False.
DEBUG = 'RENDER' not in os.environ

SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'insecure-development-key-change-before-deploying'
)

if not DEBUG and SECRET_KEY == 'insecure-development-key-change-before-deploying':
    raise ImproperlyConfigured(
        'Defina la variable de entorno SECRET_KEY en Render.'
    )

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1'
    ).split(',')
    if host.strip()
]

# Render entrega el dominio público en esta variable (ej: natgeo-api.onrender.com)
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
CSRF_TRUSTED_ORIGINS = []
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')

# Aplicaciones
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Evaluación 4: API REST
    # 'api' va primero para que sus plantillas reemplacen a las de DRF y Swagger
    'api',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'django_filters',
    'drf_spectacular',
    'drf_spectacular_sidecar',  # Swagger/ReDoc servidos desde el proyecto (sin CDN)
    'guardian',
    # Apps del proyecto
    'administracion',
    'online',
    'documentales',
    'pagos',
]

# Middleware
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # Sirve los archivos estáticos en Render (sin Nginx)
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# URLs
ROOT_URLCONF = 'CallCenterGamer.urls'

# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [TEMPLATES_DIRS],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Evaluación 4: insignia de la suscripción Explorador
                'pagos.context_processors.suscripcion',
            ],
        },
    },
]

WSGI_APPLICATION = 'CallCenterGamer.wsgi.application'

# Base de datos: en local SQLite; en Render, PostgreSQL desde DATABASE_URL
DATABASES = {
    'default': dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

# Validación de contraseñas
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Idioma y zona horaria
LANGUAGE_CODE = 'es-ES'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True

# Archivos estáticos (PPT 4). collectstatic los junta en staticfiles/ y
# WhiteNoise los sirve en Render. En Django 5.2 STATICFILES_STORAGE ya no
# existe, por eso se usa el diccionario STORAGES (equivalente).
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG else
            'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}

# Imágenes subidas (portadas de documentales)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Tipo de clave primaria
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Modelo de usuario y acceso
AUTH_USER_MODEL = 'online.Usuario'
LOGIN_URL = 'Login'
LOGIN_REDIRECT_URL = '/Inicio/'
LOGOUT_REDIRECT_URL = 'Login'

# Seguridad de las cookies
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
# Render termina HTTPS en su proxy y avisa con este encabezado
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Autenticación: modelo normal de Django + permisos por objeto de Guardian
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'guardian.backends.ObjectPermissionBackend',
]
# No se usa el usuario anónimo de Guardian (la API exige login para escribir)
ANONYMOUS_USER_NAME = None

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    # JWT para clientes REST (Postman/Thunder Client); sesión para la API navegable
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    # Por defecto: cualquiera puede leer, solo usuarios autenticados escriben
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'UPDATE_LAST_LOGIN': True,
}

# Documentación automática (Swagger / OpenAPI)
SPECTACULAR_SETTINGS = {
    'TITLE': 'API National Geographic - Documentales y Call Center',
    'DESCRIPTION': (
        'Evaluación 4 Programación Back End. API REST con Django REST '
        'Framework, autenticación JWT (Simple JWT), permisos por objeto '
        '(Django Guardian) e integración con Webpay Plus.'
    ),
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'REDOC_DIST': 'SIDECAR',
    'SWAGGER_UI_SETTINGS': {
        'deepLinking': True,
        'persistAuthorization': True,  # el token JWT se mantiene al recargar
        'displayRequestDuration': True,
        'docExpansion': 'list',
        'filter': True,
        'tryItOutEnabled': True,
        'defaultModelsExpandDepth': 0,
    },
    # Orden y descripción de las secciones en Swagger
    'TAGS': [
        {'name': 'Autenticación', 'description': 'Registro y tokens JWT (Simple JWT)'},
        {'name': 'Documentales', 'description': 'Catálogo National Geographic'},
        {'name': 'Reseñas', 'description': 'Opiniones de los usuarios (permisos por objeto con Guardian)'},
        {'name': 'Call center', 'description': 'Consultas y respuestas (permisos por objeto con Guardian)'},
        {'name': 'Pagos Webpay', 'description': 'Suscripción pagada con Webpay Plus (Transbank)'},
        {'name': 'Usuarios', 'description': 'Solo personal del call center'},
    ],
    'ENUM_NAME_OVERRIDES': {
        'TemaEnum': 'documentales.models.Documental.TEMA_OPCIONES',
    },
}

# ---------------------------------------------------------------------------
# Webpay Plus (Transbank). Sin variables de entorno usa el ambiente de
# INTEGRACIÓN con las credenciales públicas de prueba de Transbank.
# ---------------------------------------------------------------------------
WEBPAY_AMBIENTE = os.environ.get('WEBPAY_AMBIENTE', 'integracion')
WEBPAY_COMMERCE_CODE = os.environ.get('WEBPAY_COMMERCE_CODE', '')
WEBPAY_API_KEY = os.environ.get('WEBPAY_API_KEY', '')

# Integración de IA existente
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')