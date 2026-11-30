"""Valida los parámetros de la URL y responde 400 cuando el valor no es válido."""

from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError


def fecha_de(valor, nombre="fecha"):
    try:
        fecha = parse_date(valor)
    except ValueError:  # formato válido con fecha inexistente, como 2026-13-45
        fecha = None
    if fecha is None:
        raise ValidationError({nombre: "Usa una fecha válida con formato AAAA-MM-DD."})
    return fecha


def entero_de(valor, nombre):
    if not valor.isdecimal() or len(valor) > 12:
        raise ValidationError({nombre: "Debe ser un número entero positivo."})
    return int(valor)
