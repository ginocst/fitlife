"""Vistas generales: redirección de la raíz y respuestas de error en JSON."""

from django.conf import settings
from django.http import HttpResponseRedirect, JsonResponse
from django.views.decorators.http import require_safe


@require_safe  # admite solo GET y HEAD
def inicio(request):
    """Redirige la raíz del backend al sitio web."""
    return HttpResponseRedirect(settings.FRONTEND_URL + "/")


def no_encontrado(request, exception):
    return JsonResponse({"detail": "No encontrado."}, status=404)


def error_interno(request):
    # La respuesta no incluye detalles internos del sistema.
    return JsonResponse({"detail": "Error interno del servidor."}, status=500)
