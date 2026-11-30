"""
Generación del código QR de un socio, usado por la API (/api/mi-qr/)
y por el Django Admin (/qr/<uuid>.svg).
"""

import io

import qrcode
import qrcode.image.svg
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from .models import Socio


def generar_qr_svg(codigo):
    imagen = qrcode.make(
        str(codigo), image_factory=qrcode.image.svg.SvgPathImage, box_size=12
    )
    buffer = io.BytesIO()
    imagen.save(buffer)
    return buffer.getvalue()


@require_safe  # admite solo GET y HEAD
def qr_svg(request, codigo):
    """QR para el Django Admin. Acceso restringido al propio socio y al personal."""
    socio = get_object_or_404(Socio, codigo_qr=codigo)
    if not (request.user.is_staff or getattr(request.user, "socio", None) == socio):
        raise PermissionDenied
    respuesta = HttpResponse(
        generar_qr_svg(socio.codigo_qr), content_type="image/svg+xml"
    )
    respuesta["Cache-Control"] = (
        "private, max-age=3600"  # excluido de cachés compartidas
    )
    return respuesta
