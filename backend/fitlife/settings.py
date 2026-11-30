"""
Configuración del proyecto FitLife (Django 6.1).

Los valores sensibles y los que cambian entre entornos se leen del archivo .env.

Referencia: https://docs.djangoproject.com/en/6.1/ref/settings/
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Carpeta backend/, base para las rutas del proyecto.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(nombre, defecto=None):
    """Devuelve una variable de entorno. Genera un error si es obligatoria y no existe."""
    valor = os.environ.get(nombre, defecto)
    if valor is None:
        raise ImproperlyConfigured(f"Falta la variable {nombre} en el archivo .env.")
    return valor


def env_lista(nombre):
    """Devuelve como lista una variable con valores separados por coma."""
    return [x.strip() for x in env(nombre, "").split(",") if x.strip()]


# Seguridad básica
# https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# Clave secreta de Django. Debe ser distinta en producción y mantenerse privada.
SECRET_KEY = env("SECRET_KEY")

# En producción debe ser False para no exponer información interna en los errores.
DEBUG = env("DEBUG", "False") == "True"

ALLOWED_HOSTS = env_lista("ALLOWED_HOSTS")

CSRF_TRUSTED_ORIGINS = env_lista("CSRF_TRUSTED_ORIGINS")

# Arquitectura distribuida: el frontend vive en otro servidor (otro origen).
FRONTEND_URL = env("FRONTEND_URL", "http://127.0.0.1:5500").rstrip("/")

# CORS: orígenes autorizados a consumir la API desde un navegador.
# En AWS responde API Gateway; esta configuración se usa en desarrollo y como respaldo.
CORS_ALLOWED_ORIGINS = env_lista("CORS_ALLOWED_ORIGINS") or [FRONTEND_URL]
CORS_URLS_REGEX = r"^/api/.*$"

# Secreto que API Gateway agrega a cada petición. Si está definido, /api/ rechaza las
# peticiones que no lo incluyen, lo que impide evadir el límite de solicitudes.
API_GATEWAY_SECRET = env("API_GATEWAY_SECRET", "")

# Envío de cookies solo por HTTPS; activo por defecto cuando DEBUG es False.
# En un servidor sin certificado SSL se requiere COOKIE_SECURE=False; de lo contrario
# el navegador descarta la cookie de sesión y no es posible iniciar sesión.
COOKIE_SECURE = env("COOKIE_SECURE", str(not DEBUG)) == "True"
SESSION_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SECURE = COOKIE_SECURE

CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Sesiones, usadas únicamente por el Django Admin (la API usa JWT).
# Se almacenan en PostgreSQL; el navegador recibe solo el identificador en una
# cookie HttpOnly, inaccesible desde JavaScript.

# Expiración: 4 horas desde la última actividad.
SESSION_COOKIE_AGE = 60 * 60 * 4
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True

LOGIN_URL = "admin:login"

# Regla de negocio: cantidad máxima de personas simultáneas en las instalaciones.

AFORO_MAXIMO = int(env("AFORO_MAXIMO", "50"))

# Aplicaciones y middleware

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",  # lista negra de refresh tokens
    "corsheaders",
    "storages",
    "drf_spectacular",  # esquema OpenAPI de la API
    "drf_spectacular_sidecar",  # archivos de Swagger UI servidos por el propio proyecto
    "membresias",
    "accesos",
    "clases",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # debe preceder a CommonMiddleware
    "fitlife.middleware.SinCacheEnLaApi",
    "fitlife.middleware.SoloDesdeApiGateway",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "fitlife.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],  # personalización del Django Admin
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "fitlife.contexto.frontend",
            ],
        },
    },
]

WSGI_APPLICATION = "fitlife.wsgi.application"


# Base de datos PostgreSQL
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "5432"),
        "OPTIONS": {
            # Cifrado TLS. En RDS se usa "verify-full", que además verifica la identidad
            # del servidor con el certificado indicado en DB_SSLROOTCERT.
            "sslmode": env("DB_SSLMODE", "prefer"),
            "connect_timeout": 5,
        },
    }
}

if env("DB_SSLROOTCERT", ""):
    DATABASES["default"]["OPTIONS"]["sslrootcert"] = env("DB_SSLROOTCERT")


# Hash de contraseñas con salt; nunca se almacenan en texto plano.
# El primer algoritmo se aplica a las contraseñas nuevas. Los demás permiten validar las
# antiguas, que se actualizan a Argon2 en el siguiente inicio de sesión.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


# Las cuentas inician sesión con su correo, no con el nombre de usuario.
AUTHENTICATION_BACKENDS = ["fitlife.autenticacion.CorreoBackend"]


# Reglas de validación de contraseñas
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Idioma y zona horaria
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = "es-cl"

TIME_ZONE = "America/Santiago"

USE_I18N = True

USE_TZ = True

# Formatos propios de fecha (dd/mm/aa) para el Django Admin.
FORMAT_MODULE_PATH = ["fitlife.formats"]


# Archivos estáticos y documentos
# Sin S3_BUCKET se usa el disco local. Con S3_BUCKET se usa Amazon S3:
#   publico/  -> CSS, imágenes y fuentes; único prefijo con lectura pública
#   privado/  -> documentos entregados mediante URL prefirmadas temporales
# El acceso usa el rol IAM de la instancia EC2, sin claves en el código ni en el .env.

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# Destino de los archivos reunidos por `collectstatic`.
STATIC_ROOT = BASE_DIR / "staticfiles"

S3_BUCKET = env("S3_BUCKET", "")
AWS_REGION = env("AWS_REGION", "us-east-1")
URL_PREFIRMADA_SEGUNDOS = int(env("URL_PREFIRMADA_SEGUNDOS", "60"))

if S3_BUCKET:
    _S3 = {
        "bucket_name": S3_BUCKET,
        "region_name": AWS_REGION,
        "signature_version": "s3v4",
        "default_acl": None,  # sin ACL; los permisos se definen en la política del bucket
    }
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **_S3,
                "location": "privado",
                "querystring_auth": True,  # genera URL prefirmadas
                "querystring_expire": URL_PREFIRMADA_SEGUNDOS,
                "file_overwrite": False,
            },
        },
        "staticfiles": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **_S3,
                "location": "publico/static",
                "querystring_auth": False,
                "object_parameters": {"CacheControl": "public, max-age=3600"},
            },
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Correo
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

# La aplicación no envía correos. En desarrollo la salida sería la consola.
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend",
    },
}

# Django REST Framework
# Autenticación con JWT (cabecera "Authorization: Bearer <token>").
# Todos los endpoints exigen un token válido, salvo los declarados como públicos.

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "login": env("LIMITE_LOGIN", "10/min"),  # intentos de inicio de sesión por correo
        "registro": env("LIMITE_REGISTRO", "20/hour"),
    },
    "EXCEPTION_HANDLER": "fitlife.excepciones.manejar_excepcion",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# Documentación de la API (OpenAPI y Swagger UI) en /api/docs/.
# Expone la estructura de la API, por lo que en producción permanece desactivada salvo API_DOCS=True.
API_DOCS = env("API_DOCS", str(DEBUG)) == "True"

SPECTACULAR_SETTINGS = {
    "TITLE": "API de FitLife",
    "DESCRIPTION": "Control de acceso, membresías y reservas de clases. Para probar los "
    "endpoints protegidos: obtener un token en `/api/auth/token/` y pegar el valor `access` "
    "en el botón **Authorize**.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["fitlife.permisos.DocumentacionActiva"],
    "SERVE_AUTHENTICATION": [],  # la página se abre desde el navegador, sin token
    "SCHEMA_PATH_PREFIX": "/api",  # agrupa los endpoints por el primer tramo de la ruta
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    # Distingue las listas de opciones que comparten el nombre "estado".
    "ENUM_NAME_OVERRIDES": {
        "EstadoMembresia": "membresias.models.Membresia.Estado",
        "EstadoReserva": "clases.models.Reserva.Estado",
    },
}

# JSON Web Tokens
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_MINUTOS_ACCESO", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=int(env("JWT_HORAS_REFRESCO", "8"))),
    "ROTATE_REFRESH_TOKENS": True,  # cada renovación reemplaza el refresh token
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",  # firma HMAC con SHA-256
    "SIGNING_KEY": env("JWT_SIGNING_KEY", "") or SECRET_KEY,
}

# Caché en disco para los límites de intentos, compartida entre los procesos de Gunicorn.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": BASE_DIR / ".cache",
    }
}

# Registros en consola; en el servidor quedan disponibles en journald.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}
    },
    "handlers": {"consola": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "loggers": {"fitlife": {"handlers": ["consola"], "level": "INFO"}},
}
