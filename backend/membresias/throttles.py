"""Límites de solicitudes de la aplicación, complementarios al de API Gateway."""

import hashlib

from rest_framework.throttling import SimpleRateThrottle


class LimiteInicioSesion(SimpleRateThrottle):
    """
    Limita los intentos de inicio de sesión por correo para frenar la fuerza bruta.
    No se agrupa por IP porque detrás de API Gateway no es un dato confiable.
    """

    scope = "login"

    def get_cache_key(self, request, view):
        correo = str(request.data.get("email", "")).strip().lower()
        if not correo:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": hashlib.sha256(correo.encode()).hexdigest(),
        }


class LimiteRegistro(SimpleRateThrottle):
    """Limita la creación masiva de cuentas."""

    scope = "registro"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }
