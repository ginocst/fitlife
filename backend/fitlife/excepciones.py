"""Traduce errores de la base de datos a respuestas HTTP 409 o 400 en lugar de 500."""

from django.db import DataError, IntegrityError
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def manejar_excepcion(exc, context):
    if isinstance(exc, ProtectedError):
        return Response(
            {"detail": "No se puede eliminar: hay registros que dependen de este."},
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, IntegrityError):
        return Response(
            {"detail": "Los datos entran en conflicto con un registro existente."},
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, DataError):
        return Response(
            {"detail": "Los datos enviados no son válidos."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return exception_handler(exc, context)
