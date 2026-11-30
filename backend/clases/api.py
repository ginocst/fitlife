"""
API de clases y reservas.
    /api/clases/          GET: usuarios autenticados (?proximas=1 o ?fecha=AAAA-MM-DD)
                          POST, PUT, PATCH y DELETE: personal con permiso
    /api/reservas/        GET: reservas propias, o todas para el personal (?clase=ID)
                          POST {"clase": id}: crea una reserva confirmada o en espera
    /api/reservas/{id}/   DELETE: cancela la reserva y actualiza la lista de espera
"""

from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from fitlife import documentacion
from fitlife.parametros import entero_de, fecha_de
from fitlife.permisos import EsSocio, LecturaSocioEscrituraPersonal

from .models import Clase, Reserva, ReservaError
from .serializers import ClaseSerializer, ReservaSerializer


@documentacion.clases
class ClaseViewSet(viewsets.ModelViewSet):
    queryset = Clase.objects.all()
    serializer_class = ClaseSerializer
    permission_classes = [LecturaSocioEscrituraPersonal]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("proximas"):
            qs = qs.filter(inicio__gte=timezone.now())
        if params.get("fecha"):
            qs = qs.filter(inicio__date=fecha_de(params["fecha"]))
        return qs


@documentacion.reservas
class ReservaViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Reserva.objects.select_related("clase", "socio__usuario")
    serializer_class = ReservaSerializer

    def get_permissions(self):
        # Crear requiere ser socio; las demás acciones, autenticación. get_queryset limita el alcance.
        return [EsSocio()] if self.action == "create" else [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user.is_staff:
            qs = qs.filter(
                socio__usuario=user
            )  # un socio accede únicamente a sus reservas
        clase = self.request.query_params.get("clase")
        return qs.filter(clase_id=entero_de(clase, "clase")) if clase else qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reserva = Reserva.reservar(
                serializer.validated_data["clase"], request.user.socio
            )
        except ReservaError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            self.get_serializer(reserva).data, status=status.HTTP_201_CREATED
        )

    def destroy(self, request, *args, **kwargs):
        """Marca la reserva como cancelada, sin eliminarla, para conservar el historial."""
        reserva = self.get_object()
        try:
            reserva.cancelar()
        except ReservaError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(reserva).data)
