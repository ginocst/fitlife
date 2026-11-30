# FitLife: control de asistencia y reserva de clases

Plataforma web para FitLife. Resuelve tres problemas: congestión en el acceso, sobrecupo en las clases grupales e ingreso de personas con la membresía vencida.

## Aplicación desplegada (AWS)

| Qué                                                  | Dirección                                                 |
| ---------------------------------------------------- | --------------------------------------------------------- |
| Sitio (EC2 frontend)                                 | `http://34.194.150.235/`                                  |
| API (Amazon API Gateway)                             | `https://6v3r9fmlq7.execute-api.us-east-1.amazonaws.com/api/` |
| Django Admin (EC2 backend, solo desde IP autorizada) | `http://54.197.181.146/admin/`                            |

## Arquitectura

## Funcionalidades

| Requerimiento                                            | Dónde se resuelve                                   |
| -------------------------------------------------------- | --------------------------------------------------- |
| CRUD de planes, pagos, membresías y clases               | Página **Gestión**, Django Admin y API              |
| Validación y registro de acceso por QR                   | Página **Recepción** y `POST /api/accesos/validar/` |
| Reserva de clases con cupos y lista de espera automática | Página **Clases** y `/api/reservas/`                |
| Aforo en tiempo real                                     | Página **Aforo** (cada 5 s) y `GET /api/dashboard/` |

**Reglas de negocio principales:**

- Un **pago** crea la membresía o extiende la vigente; anularlo descuenta esos días.
- Una membresía activa cuya fecha pasó se marca **vencida** automáticamente.
- **Congelar** pausa la membresía; al descongelar se devuelven los días congelados.
- El mismo QR registra **entrada y salida**. Se rechaza el acceso por código desconocido, falta de membresía, membresía vencida o congelada, y aforo completo.
- Si una clase está llena, la reserva queda **en espera**; al cancelar alguien (o al aumentar el cupo) el primero de la lista sube solo.

## Estructura

```
backend/                 API Django (se ejecuta en la EC2 backend)
  fitlife/               configuración, permisos, middleware, pruebas
  membresias/            planes, socios, membresías, pagos, autenticación
  accesos/               validación del QR y aforo
  clases/                clases, reservas y lista de espera
  templates/  static/    personalización del Django Admin
  documentos_privados/   documentos que se entregan con URL prefirmada
frontend/                sitio web en HTML y JS (EC2 frontend);                                           recursos/ se publica en S3
deploy/                  Nginx, Gunicorn y construcción del frontend
infra/                   políticas de S3 e IAM, Lambda de respaldo, agente de CloudWatch
scripts/                 pruebas de la API y del rate limit
```

## Roles y usuarios de prueba

Se inicia sesión con el **correo** y la contraseña.

Se crean con `python manage.py cargar_datos`. La contraseña **no está en el código**: se toma de la variable `CLAVE_DEMO` o se genera al azar.

|Correo|Rol|Qué puede hacer|
|---|---|---|
|`admin@fitlife.cl`|Administrador|Todo, incluido el Django Admin|
|`recepcion@fitlife.cl`|Recepción|Validar accesos, ver el aforo, registrar pagos, congelar membresías|
|`gabriela@live.cl`, `iara@live.cl`, `sofia@live.cl`|Socio con membresía activa|Ver su QR, reservar y cancelar clases|
|`angie@live.cl`|Socio con membresía por vencer|Ver su QR, reservar y cancelar clases|
|`rebeca@live.cl`|Socio con membresía vencida|Su acceso es rechazado|
|`abigail@live.cl`|Socio con membresía congelada|Su acceso es rechazado|
|`maria@live.cl`|Socio sin membresía|No puede entrar ni reservar|

Al registrarse se valida solo el **formato** del RUT (por ejemplo `12.345.678-5`)

## API REST

Documentación interactiva (OpenAPI y Swagger UI) en `/api/docs/`; el esquema está en `/api/schema/`. Se activa con `API_DOCS=True` en el `.env` (por defecto, solo si `DEBUG=True`).

Autenticación: cabecera `Authorization: Bearer <token de acceso>`.

|Método y ruta|Quién|Qué hace|
|---|---|---|
|`GET /api/salud`|Público|Estado del backend y de la base|
|`GET /api/aforo/`|Público|Porcentaje de ocupación|
|`POST /api/auth/token/`|Público|Inicia sesión: entrega `access` y `refresh`|
|`POST /api/auth/token/refrescar/`|Con refresh|Renueva los tokens|
|`POST /api/auth/logout/`|Con refresh|Anula el refresh token|
|`POST /api/auth/registro/`|Público|Crea un socio|
|`GET /api/auth/yo/`|Autenticado|Datos y permisos del usuario|
|`GET /api/planes/`, `GET /api/planes/{id}/`|Público|Planes a la venta|
|`POST/PUT/PATCH/DELETE /api/planes/`|Personal con permiso|CRUD de planes|
|`GET /api/clases/`|Autenticado|Clases (`?proximas=1`, `?fecha=AAAA-MM-DD`)|
|`POST/PUT/PATCH/DELETE /api/clases/`|Personal con permiso|CRUD de clases|
|`GET/POST/PUT/PATCH/DELETE /api/membresias/`|Personal con permiso|CRUD de membresías|
|`POST /api/membresias/{id}/congelar/` y `/descongelar/`|Personal con permiso|Cambia el estado|
|`GET/POST/PUT/PATCH/DELETE /api/pagos/`|Personal con permiso|CRUD de pagos|
|`GET /api/socios/`|Personal|Consulta de socios|
|`GET/POST /api/reservas/`, `DELETE /api/reservas/{id}/`|Socio (las suyas) y personal|Reservar y cancelar|
|`GET /api/mi-panel/`, `GET /api/mi-qr/`|Socio|Sus datos y su QR|
|`POST /api/accesos/validar/`, `GET /api/accesos/`|Personal|Validar QR y ver registros|
|`GET /api/dashboard/`|Personal|Datos del aforo|
|`GET /api/documentos/reglamento/`|Autenticado|URL prefirmada de S3|

## Seguridad

- Contraseñas con **Argon2id** y salt; JWT de corta duración con rotación y lista negra.
- Autorización por rol y por dueño del recurso.
- API accesible solo a través de API Gateway (cabecera secreta), con límite de solicitudes.
- CORS restringido, Content-Security-Policy y cabeceras de seguridad en el frontend.
- RDS cifrado, sin acceso público y con TLS verificado; S3 cifrado, privado salvo `publico/`.
- Secretos solo en `.env`; las credenciales de AWS vienen del rol IAM.