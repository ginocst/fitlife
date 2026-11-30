"""
Autenticación con JWT.
    POST /api/auth/token/            credenciales -> tokens de acceso y refresco
    POST /api/auth/token/refrescar/  renueva los tokens y anula el refresco anterior
    POST /api/auth/logout/           anula el token de refresco
    POST /api/auth/registro/         registra un socio y entrega sus tokens
    GET  /api/auth/yo/               datos y permisos del usuario autenticado
"""

from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from fitlife import documentacion

from .serializers import RegistroSerializer
from .throttles import LimiteInicioSesion, LimiteRegistro


class TokenPorCorreoSerializer(TokenObtainPairSerializer):
    username_field = "email"  # la petición lleva "email" y "password"


class IniciarSesionView(TokenObtainPairView):
    """Recibe el correo y la contraseña, y entrega los tokens de acceso y refresco."""

    serializer_class = TokenPorCorreoSerializer
    throttle_classes = [LimiteInicioSesion]


class RenovarSesionView(TokenRefreshView):
    """Entrega un par de tokens nuevo y anula el token de refresco recibido."""


class CerrarSesionView(TokenBlacklistView):
    """Anula el token de refresco."""


@documentacion.registro
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([LimiteRegistro])
def registro(request):
    serializer = RegistroSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    usuario = serializer.save()
    refresh = RefreshToken.for_user(usuario)
    return Response(
        {"access": str(refresh.access_token), "refresh": str(refresh)},
        status=status.HTTP_201_CREATED,
    )


@documentacion.yo
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def yo(request):
    """Datos usados por el frontend para el menú. Cada endpoint aplica su propia autorización."""
    u = request.user
    return Response(
        {
            "usuario": u.username,
            "nombre": u.first_name or u.username,
            "es_personal": u.is_staff,
            "es_socio": hasattr(u, "socio"),
            "permisos": sorted(u.get_all_permissions()) if u.is_staff else [],
        }
    )
