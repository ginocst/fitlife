"""
Descripción OpenAPI de los endpoints que drf-spectacular no puede deducir del código:
las vistas basadas en funciones, los filtros por URL y las acciones propias.
Cada definición se aplica como decorador sobre la vista correspondiente.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers

from accesos.serializers import RegistroAccesoSerializer, ValidarCodigoSerializer
from clases.serializers import ReservaSerializer
from membresias.serializers import MembresiaSerializer, RegistroSerializer


def objeto(titulo, /, **campos):
    """Declara una respuesta JSON que no proviene de un serializer del proyecto."""
    return inline_serializer(name=titulo, fields=campos)


def texto(**opciones):
    return serializers.CharField(**opciones)


def entero():
    return serializers.IntegerField()


def parametro(nombre, descripcion, tipo=OpenApiTypes.STR):
    return OpenApiParameter(nombre, tipo, description=descripcion)


# ---- Servicio ----
_estado_salud = {"estado": texto(), "base_datos": texto()}

salud = extend_schema(
    summary="Estado del backend y de la base de datos",
    responses={
        200: objeto("Salud", **_estado_salud),
        503: objeto("SaludConError", **_estado_salud),
    },
)

reglamento = extend_schema(
    summary="Enlace temporal al reglamento almacenado en S3",
    responses={200: objeto("Reglamento", url=serializers.URLField(), expira_en_segundos=entero())},
)

# ---- Autenticación ----
registro = extend_schema(
    summary="Registra un socio y entrega sus tokens",
    request=RegistroSerializer,
    responses={201: objeto("Tokens", access=texto(), refresh=texto())},
)

yo = extend_schema(
    summary="Datos y permisos del usuario autenticado",
    responses={
        200: objeto(
            "UsuarioActual",
            usuario=texto(),
            nombre=texto(),
            es_personal=serializers.BooleanField(),
            es_socio=serializers.BooleanField(),
            permisos=serializers.ListField(child=texto()),
        )
    },
)

# ---- Socio ----
mi_panel = extend_schema(
    summary="Membresía, reservas y accesos del socio autenticado",
    responses={
        200: objeto(
            "MiPanel",
            nombre=texto(),
            rut=texto(),
            codigo_qr=serializers.UUIDField(),
            membresia=MembresiaSerializer(allow_null=True),
            reservas=inline_serializer(
                name="MiReserva",
                many=True,
                fields={
                    "clase": texto(),
                    "inicio": serializers.DateTimeField(),
                    "estado": texto(),
                    "posicion_espera": serializers.IntegerField(allow_null=True),
                },
            ),
            accesos=inline_serializer(
                name="MiAcceso",
                many=True,
                fields={
                    "fecha_hora": serializers.DateTimeField(),
                    "tipo": texto(),
                    "resultado": texto(),
                    "motivo": texto(),
                },
            ),
        )
    },
)

mi_qr = extend_schema(
    summary="Código QR del socio autenticado, en SVG",
    responses={(200, "image/svg+xml"): OpenApiTypes.STR},
)

# ---- Accesos y aforo ----
validar_codigo = extend_schema(
    summary="Valida un código QR y registra la entrada o salida",
    request=ValidarCodigoSerializer,
    responses={200: RegistroAccesoSerializer},
)

aforo = extend_schema(
    summary="Porcentaje de ocupación del gimnasio",
    responses={200: objeto("Aforo", porcentaje=entero())},
)

dashboard = extend_schema(
    summary="Datos del panel de aforo",
    responses={
        200: objeto(
            "Dashboard",
            aforo_actual=entero(),
            aforo_maximo=entero(),
            porcentaje=entero(),
            nivel=serializers.ChoiceField(choices=["bajo", "medio", "alto"]),
            entradas_hoy=entero(),
            denegados_hoy=entero(),
            tiempo_promedio_ms=serializers.FloatField(),
            membresias=serializers.DictField(child=entero()),
            dentro=serializers.ListField(child=texto()),
            clases_hoy=inline_serializer(
                name="ClaseDeHoy",
                many=True,
                fields={
                    "nombre": texto(),
                    "inicio": texto(),
                    "sala": texto(),
                    "confirmadas": entero(),
                    "cupo": entero(),
                    "en_espera": entero(),
                },
            ),
            ultimos_accesos=inline_serializer(
                name="UltimoAcceso",
                many=True,
                fields={
                    "hora": texto(),
                    "socio": texto(),
                    "tipo": texto(),
                    "resultado": texto(),
                    "motivo": texto(),
                },
            ),
            actualizado=texto(),
        )
    },
)

# ---- Filtros y acciones de los ViewSets ----
planes = extend_schema_view(
    list=extend_schema(summary="Lista los planes (público; el personal ve también los inactivos)"),
    retrieve=extend_schema(summary="Muestra un plan (público)"),
)

accesos = extend_schema_view(
    list=extend_schema(
        parameters=[parametro("fecha", "Día a consultar (AAAA-MM-DD). Por defecto, hoy.", OpenApiTypes.DATE)]
    )
)

socios = extend_schema_view(
    list=extend_schema(parameters=[parametro("buscar", "Filtra por nombre o RUT.")])
)

membresias = extend_schema_view(
    list=extend_schema(parameters=[parametro("estado", "ACTIVA, VENCIDA o CONGELADA.")]),
    congelar=extend_schema(summary="Congela la membresía", request=None),
    descongelar=extend_schema(summary="Reactiva la membresía", request=None),
)

clases = extend_schema_view(
    list=extend_schema(
        parameters=[
            parametro("proximas", "Con valor 1, solo las clases que no han comenzado."),
            parametro("fecha", "Día de las clases (AAAA-MM-DD).", OpenApiTypes.DATE),
        ]
    )
)

reservas = extend_schema_view(
    list=extend_schema(parameters=[parametro("clase", "ID de la clase.", OpenApiTypes.INT)]),
    create=extend_schema(summary="Reserva una clase: queda confirmada o en espera"),
    destroy=extend_schema(summary="Cancela una reserva", responses={200: ReservaSerializer}),
)
