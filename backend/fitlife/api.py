"""
Endpoints de servicio.
    GET /api/salud/                    estado del backend y la base de datos (público)
    GET /api/documentos/reglamento/    URL prefirmada del reglamento en S3 (requiere token)
"""

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import DatabaseError, connection
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import documentacion

REGLAMENTO = "documentos/reglamento.pdf"


@documentacion.salud
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def salud(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return Response(
            {"estado": "error", "base_datos": "sin conexión"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return Response({"estado": "ok", "base_datos": "ok"})


@documentacion.reglamento
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reglamento(request):
    """Devuelve un enlace temporal al documento privado a usuarios autenticados."""
    if not settings.S3_BUCKET:
        return Response(
            {"detail": "El almacenamiento S3 no está configurado en este entorno."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    if not default_storage.exists(REGLAMENTO):
        return Response(
            {"detail": "El documento aún no se ha subido."},
            status=status.HTTP_404_NOT_FOUND,
        )
    return Response(
        {
            "url": default_storage.url(REGLAMENTO),
            "expira_en_segundos": settings.URL_PREFIRMADA_SEGUNDOS,
        }
    )
