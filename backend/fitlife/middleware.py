"""Middleware del proyecto."""

import hmac

from django.conf import settings
from django.http import JsonResponse


class SoloDesdeApiGateway:
    """
    Restringe la API a las peticiones recibidas a través de Amazon API Gateway.

    API Gateway agrega la cabecera X-Origen-Gateway con un secreto compartido; las peticiones
    sin ese valor reciben 403. Si API_GATEWAY_SECRET está vacío, no se aplica la restricción.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        secreto = settings.API_GATEWAY_SECRET
        ruta = request.path_info
        if secreto and (ruta == "/api" or ruta.startswith("/api/")):
            enviado = request.headers.get("X-Origen-Gateway", "")
            # La comparación en tiempo constante evita deducir el secreto midiendo las respuestas.
            if not hmac.compare_digest(enviado.encode(), secreto.encode()):
                return JsonResponse(
                    {"detail": "La API solo se puede usar a través de API Gateway."},
                    status=403,
                )
        return self.get_response(request)


class SinCacheEnLaApi:
    """Impide almacenar en caché las respuestas de la API, que contienen datos personales y tokens."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if request.path_info.startswith("/api"):
            respuesta.headers.setdefault("Cache-Control", "no-store")
        return respuesta
