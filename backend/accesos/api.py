"""
API de accesos y aforo.
    POST /api/accesos/validar/  {"codigo": "..."} valida el QR y registra entrada o salida (personal)
    GET  /api/accesos/          registros del día o de ?fecha=AAAA-MM-DD (personal, solo lectura)
    GET  /api/dashboard/        datos del panel de aforo (personal)
    GET  /api/aforo/            porcentaje de ocupación (público)

Todos requieren un token JWT, excepto el aforo.
"""

from django.conf import settings
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response

from fitlife import documentacion
from fitlife.parametros import fecha_de

from .models import RegistroAcceso
from .serializers import RegistroAccesoSerializer, ValidarCodigoSerializer
from .servicios import aforo_actual, datos_dashboard, procesar_codigo


@documentacion.accesos
class RegistroAccesoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = RegistroAcceso.objects.select_related("socio__usuario")
    serializer_class = RegistroAccesoSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        texto = self.request.query_params.get("fecha")
        fecha = fecha_de(texto) if texto else timezone.localdate()
        return super().get_queryset().filter(fecha_hora__date=fecha)


@documentacion.validar_codigo
@api_view(["POST"])
@permission_classes([IsAdminUser])
def validar_codigo(request):
    serializer = ValidarCodigoSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    registro = procesar_codigo(serializer.validated_data["codigo"])
    return Response(RegistroAccesoSerializer(registro).data)


@documentacion.dashboard
@api_view(["GET"])
@permission_classes([IsAdminUser])
def dashboard(request):
    return Response(datos_dashboard())


@documentacion.aforo
@api_view(["GET"])
@authentication_classes([])  # sin autenticación: un token vencido no bloquea la consulta
@permission_classes([AllowAny])
def aforo_publico(request):
    actual, maximo = aforo_actual(), settings.AFORO_MAXIMO
    return Response({"porcentaje": round(actual * 100 / maximo) if maximo else 0})
