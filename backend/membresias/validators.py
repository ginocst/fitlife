"""
Validación del formato del RUT: 7 u 8 dígitos, guion y dígito verificador (número o K).
No se comprueba la correspondencia del dígito verificador.
"""

import re

from django.core.exceptions import ValidationError

FORMATO_RUT = re.compile(r"[0-9]{7,8}-[0-9K]")  # se evalúa sobre el RUT normalizado


def normalizar_rut(rut):
    """Quita puntos y espacios: '12.345.678-5' -> '12345678-5'."""
    limpio = str(rut).replace(".", "").replace("-", "").replace(" ", "").upper()
    return f"{limpio[:-1]}-{limpio[-1]}" if len(limpio) > 1 else limpio


def formatear_rut(rut):
    """Agrega puntos para mostrar el RUT: '12345678-5' -> '12.345.678-5'."""
    numero, _, dv = normalizar_rut(rut).partition("-")
    return f"{int(numero):,}".replace(",", ".") + f"-{dv}" if numero.isdigit() else rut


def validar_rut(rut):
    """Genera ValidationError si el formato del RUT no es válido."""
    if not FORMATO_RUT.fullmatch(normalizar_rut(rut)):
        raise ValidationError("Formato de RUT inválido. Ejemplo: 12.345.678-5")
