"""
API de membresías.
    /api/planes/        GET: público. Escritura: personal con permiso
    /api/socios/        GET: personal
    /api/membresias/    CRUD del personal y acciones /{id}/congelar/ y /{id}/descongelar/
    /api/pagos/         CRUD del personal; crear o eliminar un pago actualiza la membresía
    /api/mi-panel/      GET: datos del socio autenticado
    /api/mi-qr/         GET: código QR del socio autenticado en SVG
"""

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from fitlife import documentacion
from fitlife.permisos import (
    EsSocio,
    LecturaPublicaEscrituraPersonal,
    PersonalConPermiso,
    PuedeCambiar,
)

from .models import Membresia, Pago, Plan, Socio
from .serializers import (
    MembresiaSerializer,
    PagoSerializer,
    PlanSerializer,
    SocioSerializer,
)
from .validators import formatear_rut
from .views import generar_qr_svg


@documentacion.planes
class PlanViewSet(viewsets.ModelViewSet):
    queryset = Plan.objects.all()
    serializer_class = PlanSerializer
    permission_classes = [LecturaPublicaEscrituraPersonal]

    def get_queryset(self):
        # Solo el personal ve los planes inactivos.
        qs = super().get_queryset()
        return qs if self.request.user.is_staff else qs.filter(activo=True)


@documentacion.socios
class SocioViewSet(viewsets.ReadOnlyModelViewSet):
    """Consulta de socios. Las altas se realizan desde el registro web o el admin."""

    queryset = Socio.objects.select_related("usuario")
    serializer_class = SocioSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        qs = super().get_queryset()
        buscar = self.request.query_params.get("buscar")
        if buscar:  # ?buscar=texto filtra por nombre o RUT
            qs = qs.filter(usuario__first_name__icontains=buscar) | qs.filter(
                rut__icontains=buscar
            )
        return qs


@documentacion.membresias
class MembresiaViewSet(viewsets.ModelViewSet):
    queryset = Membresia.objects.select_related("socio__usuario", "plan")
    serializer_class = MembresiaSerializer
    permission_classes = [PersonalConPermiso]

    def get_queryset(self):
        Membresia.vencer_caducadas()  # actualiza los estados antes de responder
        qs = super().get_queryset()
        estado = self.request.query_params.get("estado")  # ?estado=VENCIDA
        return qs.filter(estado=estado) if estado else qs

    @action(detail=True, methods=["post"], permission_classes=[PuedeCambiar])
    def congelar(self, request, pk=None):
        return self._cambiar(self.get_object().congelar, request)

    @action(detail=True, methods=["post"], permission_classes=[PuedeCambiar])
    def descongelar(self, request, pk=None):
        return self._cambiar(self.get_object().descongelar, request)

    def _cambiar(self, metodo, request):
        try:
            metodo()
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(self.get_object()).data)


class PagoViewSet(viewsets.ModelViewSet):
    queryset = Pago.objects.select_related("socio__usuario", "plan", "membresia")
    serializer_class = PagoSerializer
    permission_classes = [PersonalConPermiso]


@documentacion.mi_panel
@api_view(["GET"])
@permission_classes([EsSocio])
def mi_panel(request):
    """Datos del socio asociado al token. No admite identificadores, por lo que no expone datos de terceros."""
    socio = request.user.socio
    Membresia.vencer_caducadas()
    membresia = socio.membresia_actual()
    reservas = (
        socio.reservas.select_related("clase")
        .filter(clase__inicio__gte=timezone.now())
        .exclude(estado="CANCELADA")
    )
    return Response(
        {
            "nombre": str(socio),
            "rut": formatear_rut(socio.rut),
            "codigo_qr": str(socio.codigo_qr),
            "membresia": MembresiaSerializer(membresia).data if membresia else None,
            "reservas": [
                {
                    "clase": r.clase.nombre,
                    "inicio": r.clase.inicio,
                    "estado": r.estado,
                    "posicion_espera": r.posicion_espera,
                }
                for r in reservas
            ],
            "accesos": [
                {
                    "fecha_hora": a.fecha_hora,
                    "tipo": a.tipo,
                    "resultado": a.resultado,
                    "motivo": a.motivo,
                }
                for a in socio.accesos.all()[:5]
            ],
        }
    )


@documentacion.mi_qr
@api_view(["GET"])
@permission_classes([EsSocio])
def mi_qr(request):
    respuesta = HttpResponse(
        generar_qr_svg(request.user.socio.codigo_qr), content_type="image/svg+xml"
    )
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta
