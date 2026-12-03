# API REST National Geographic — Documentales y Call Center

**Evaluación N° 4 — Programación Back End (Primavera 2026)**
Docente: Boris Astorga · Estudiante: Nicolás Soto · INACAP Maipú

Esta entrega continúa el proyecto de la Evaluación 3 (catálogo de documentales National Geographic integrado con un call center) y le agrega una **API REST** con:

| Requisito de la pauta | Implementación |
|---|---|
| Django REST Framework | Serializers, ViewSets y `DefaultRouter` en la app `api` (`serializers.py`, `api.py`, `urls.py`, como en la PPT 3) |
| Simple JWT | Login con token de acceso y refresh, rotación de refresh y lista negra al cerrar sesión |
| Django Guardian | Permisos **por objeto**: cada cliente solo puede ver o editar *sus* consultas, *sus* reseñas y *sus* pagos |
| Integración externa | **Webpay Plus (Transbank, Chile)**: pago de una suscripción "Explorador" |
| Deploy en Render | `build.sh`, WhiteNoise, Gunicorn, PostgreSQL con `dj-database-url` (PPT 4) |
| Documentación | Guía visual en `/api/guia/`, Swagger en `/api/docs/`, ReDoc en `/api/redoc/`, este archivo y colección de Postman |

**URL en Render:** https://natgeo-api-eva4.onrender.com · Guía de la API: https://natgeo-api-eva4.onrender.com/api/guia/

---

## 1. Tecnologías

- Python 3.13, Django 5.2
- djangorestframework, djangorestframework-simplejwt, django-guardian
- django-filter (filtros), drf-spectacular (Swagger/OpenAPI)
- transbank-sdk (Webpay Plus)
- dj-database-url, psycopg2-binary, whitenoise, gunicorn (deploy)

## 2. Estructura

```
CallCenterGamer/   configuración (settings.py, urls.py)
online/            usuarios, consultas (Preguntas) y respuestas del call center
administracion/    panel web del personal
documentales/      catálogo National Geographic y reseñas
api/               EVALUACIÓN 4: API REST
  ├─ serializers.py    modelos <-> JSON
  ├─ api.py            ViewSets (CRUD)
  ├─ urls.py           router de DRF + rutas JWT + Swagger
  ├─ portal.py         guía visual de la API (/api/guia/)
  ├─ permissions.py    permisos (modelo y objeto con Guardian)
  ├─ signals.py        asigna permisos de Guardian al crear objetos
  ├─ templates/        guía, Swagger, ReDoc y API navegable con diseño NatGeo
  ├─ tests.py          34 pruebas automáticas de la API
  └─ management/commands/preparar_demo.py
pagos/             EVALUACIÓN 4: integración Webpay Plus
  ├─ models.py         modelo Pago
  ├─ webpay.py         crear / confirmar (commit) / anular transacciones
  └─ views.py          páginas de suscripción y return URL de Webpay
build.sh           script de construcción para Render
api/static/api/     estilos de la API y colección de Postman / Thunder Client
```

## 3. Ejecutar en local (Windows)

Doble clic en **`Start Servidor Web.bat`** (crea `.venv`, instala dependencias, migra y levanta el servidor en el puerto 8001), o a mano:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py preparar_demo
python manage.py runserver 127.0.0.1:8001
```

- Sitio web: http://127.0.0.1:8001/
- **Guía de la API: http://127.0.0.1:8001/api/guia/**
- API navegable: http://127.0.0.1:8001/api/
- Swagger: http://127.0.0.1:8001/api/docs/ · ReDoc: http://127.0.0.1:8001/api/redoc/
- Admin de Django: http://127.0.0.1:8001/admin/

Pruebas automáticas (65 en total: 31 de la Evaluación 3 + 34 de la API):

```powershell
python manage.py test
```

## 4. Autenticación con JWT

1. Obtener los tokens (el campo de usuario se llama `usuario`):

```http
POST /api/auth/token/
Content-Type: application/json

{"usuario": "explorador1", "password": "Explorador-2026"}
```

Respuesta: `{"refresh": "...", "access": "..."}`

2. Enviar el token de acceso en cada petición protegida:

```
Authorization: Bearer <access>
```

3. El `access` dura 60 minutos. Para renovarlo: `POST /api/auth/token/refresh/` con `{"refresh": "..."}`. El refresh dura 1 día y **rota** (cada uso entrega uno nuevo y el anterior queda en la lista negra).

## 5. Endpoints

Base: `/api/`. Las listas vienen paginadas (10 por página: `?page=2`).

### Autenticación

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `auth/registro/` | Público | Crea un cliente y devuelve sus tokens |
| POST | `auth/token/` | Público | Login: entrega `access` y `refresh` |
| POST | `auth/token/refresh/` | Público | Renueva el `access` |
| POST | `auth/token/verify/` | Público | Verifica si un token es válido |
| POST | `auth/logout/` | Con token | Invalida el `refresh` (lista negra) |
| GET / PATCH | `auth/perfil/` | Con token | Ver o editar mi perfil (incluye si tengo suscripción activa) |

### Documentales

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `documentales/` | Público | Lista. Filtros: `?tema=`, `?disponibilidad=`, `?clasificacion=`, `?anio=`; búsqueda `?search=`; orden `?ordering=-anio` |
| GET | `documentales/{id}/` | Público | Detalle con promedio de reseñas y `url_ficha` (enlace a la ficha web) |
| GET | `documentales/{id}/resenas/` | Público | Reseñas del documental |
| POST / PUT / PATCH / DELETE | `documentales/` · `documentales/{id}/` | Admin | CRUD del catálogo |

Valores de `tema`: `naturaleza`, `ciencia`, `exploracion`, `oceanos`, `historia`.
Valores de `disponibilidad`: `disponible`, `proximamente`, `no_disponible`.

### Reseñas

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `resenas/` | Público | Lista (`?documental=`, `?puntuacion=`) |
| POST | `resenas/` | Con token | Publicar (una por documental) |
| GET | `resenas/mias/` | Con token | Reseñas que puedo editar (consulta a Guardian) |
| PATCH / DELETE | `resenas/{id}/` | Autor o admin | Otro usuario recibe **403** |

Ejemplo de cuerpo: `{"documental": 1, "puntuacion": 5, "destacado": "aventura", "comentario": "..."}`
(`destacado`: `fauna`, `paisajes`, `ciencia`, `aventura`)

### Call center (consultas)

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `consultas/` | Con token | El cliente ve **solo las suyas**; admin y técnico ven todas. Filtros `?Estado=`, `?Prioridad=`, `?Categoria=`, `?Documental=` |
| POST | `consultas/` | Con token | Crear consulta (opcionalmente sobre un documental) |
| GET / PATCH / DELETE | `consultas/{id}/` | Dueño o personal | Una consulta ajena responde **404** |
| GET / POST | `consultas/{id}/respuestas/` | Dueño o personal | Ver la conversación o responder |
| GET | `usuarios/` | Admin o técnico | Listado de usuarios |

Ejemplo de cuerpo:

```json
{"Titulo": "Disponibilidad de Free Solo", "Pregunta": "¿Está en 4K?", "Categoria": "contenido", "Documental": 1}
```

- `Categoria`: `contenido`, `educativo`, `acceso_digital`, `otros`.
- `Estado` y `Prioridad` solo los cambia el personal (para el cliente son de solo lectura).
- **Integración entre apps:** la respuesta trae `documental_info.url_ficha`, el enlace directo a la ficha del documental, como pedía la Evaluación 3.
- Cuando el personal responde, la consulta pasa de `abierto` a `en_proceso`.

### Pagos (Webpay Plus)

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `pagos/planes/` | Público | Planes y precios |
| POST | `pagos/iniciar/` | Con token | Crea la transacción en Transbank. Cuerpo: `{"plan": "explorador_mensual"}` |
| GET | `pagos/` · `pagos/{id}/` | Con token | Mis pagos (Guardian); el admin ve todos |

## 6. Permisos con Django Guardian

Guardian permite dar permisos sobre **un objeto específico** y no sobre toda la tabla.

- Al crear una **reseña**, su autor recibe `change_resena` y `delete_resena` *sobre esa reseña*.
- Al crear una **consulta**, su dueño recibe `view_`, `change_` y `delete_preguntas` *sobre esa consulta*.
- Al iniciar un **pago**, su dueño recibe `view_pago` *sobre ese pago*.

Los permisos se asignan con señales `post_save` (`api/signals.py`), así que funcionan igual si el objeto se crea desde la API, el sitio web o el admin. Las listas se filtran con `get_objects_for_user()` y los permisos se revisan con `DjangoObjectPermissions` (`api/permissions.py`). En el admin, los modelos `Preguntas`, `Resena` y `Pago` tienen el botón **"Permisos de objeto"** para verlos y editarlos.

Para que Guardian funcione con el usuario personalizado, `Usuario` ahora hereda también de `PermissionsMixin` (migración `online/0007`).

## 7. Integración externa: Webpay Plus

El suscriptor "Explorador" obtiene un beneficio real en el call center: **sus consultas entran con prioridad alta**.

Flujo:

1. `POST /api/pagos/iniciar/` (o el botón **Pagar con Webpay** en `/Suscripcion/`): el backend llama a `Transaction.create()` y Transbank devuelve un `token` y una `url`.
2. El navegador envía `token_ws` a esa URL (formulario POST) y el cliente paga en Webpay. Desde Postman, abra en el navegador el enlace `abrir_en_navegador` que devuelve la API.
3. Transbank devuelve al cliente a `/Suscripcion/webpay/retorno/`, donde el backend hace `commit()` y guarda el resultado. También se manejan la anulación por el usuario y el tiempo agotado.

Se usa el **ambiente de integración** de Transbank con sus credenciales públicas de prueba, así que no se cobra dinero real.

| Tarjeta de prueba | Número | Resultado |
|---|---|---|
| VISA | 4051 8856 0044 6623 | Aprobada |
| Mastercard | 5186 0595 5959 0568 | Rechazada |

CVV `123`, cualquier fecha de vencimiento futura. En la autenticación del banco simulado: RUT `11.111.111-1`, clave `123`.

Para usar un comercio real, defina `WEBPAY_AMBIENTE=produccion`, `WEBPAY_COMMERCE_CODE` y `WEBPAY_API_KEY`.

## 8. Deploy en Render (PPT 4)

1. **PostgreSQL**: New → PostgreSQL → plan *Free*. Copie la *Internal Database URL*. Ojo: la base gratuita de Render **vence 30 días después de crearla**.
2. **Web Service**: New → Web Service → conectar este repositorio de GitHub.
   - Runtime: Python 3
   - Build Command: `./build.sh`
   - Start Command: `gunicorn CallCenterGamer.wsgi:application`
   - Instance type: Free
3. **Variables de entorno**:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | Internal Database URL de la base PostgreSQL |
| `SECRET_KEY` | Una clave larga y aleatoria |
| `PYTHON_VERSION` | `3.13` (opcional: también lo indica el archivo `.python-version`) |
| `ADMIN_USUARIO` · `ADMIN_CORREO` · `ADMIN_PASSWORD` | Datos del administrador que crea `build.sh` |
| `DEMO_PASSWORD` | *(Opcional)* Crea las cuentas de prueba de la sección 10 con esta contraseña |

`build.sh` instala las dependencias, ejecuta `collectstatic` y `migrate`, carga el catálogo y crea el administrador. Render define la variable `RENDER`, por eso en producción `DEBUG` queda en `False` automáticamente, y `RENDER_EXTERNAL_HOSTNAME` se agrega sola a `ALLOWED_HOSTS`.

El plan gratuito se "duerme" tras 15 minutos sin visitas; la primera petición puede tardar cerca de un minuto en responder.

## 9. Probar con Postman o Thunder Client

Importe `api/static/api/NatGeo_API.postman_collection.json` (Thunder Client: *Collections → Import*). Cambie la variable `base_url` por la URL de Render y ejecute **Login (obtener JWT)**: el token se guarda automáticamente en la variable `access`.

## 10. Cuentas de prueba (opcional)

Si se define la variable `DEMO_PASSWORD`, `build.sh` crea estas cuentas con reseñas y consultas de ejemplo, pensadas para revisar los permisos de Guardian sin tener que registrar usuarios:

| Usuario | Rol | Qué permite comprobar |
|---|---|---|
| `ana_explora` | Cliente | Ve y edita solo sus 2 reseñas y su consulta sobre *Free Solo* |
| `beto_explora` | Cliente | No puede editar las reseñas de Ana (403) ni ver su consulta (404) |
| `tecnico_ng` | Técnico | Ve todas las consultas y puede cambiar su Estado y Prioridad |

La contraseña de las tres cuentas es el valor de `DEMO_PASSWORD`. No se guarda en el repositorio: se entrega junto con la URL de Render.
