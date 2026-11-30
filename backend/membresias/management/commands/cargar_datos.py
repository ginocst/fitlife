"""
Carga datos de prueba: usuarios por rol, planes, membresías en cada estado, pagos,
clases con lista de espera y accesos del día. No realiza cambios si ya existen datos.

La contraseña de las cuentas se toma de la variable CLAVE_DEMO. Si no está definida,
se genera una aleatoria y se muestra al finalizar.
"""

import os
import secrets
from datetime import timedelta

from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accesos.servicios import procesar_codigo
from clases.models import Clase, Reserva
from membresias.models import Membresia, Pago, Plan, Socio

PLANES = [  # (nombre, precio, días, descripción)
    ("Pase diario", 5000, 1, "Ideal para probar."),
    ("Mensual", 29990, 30, "Acceso libre y clases grupales."),
    ("Trimestral", 79990, 90, "Ahorra un 11% frente al mensual."),
    ("Anual", 249990, 365, "El mejor precio por mes."),
]

# (usuario, nombre, apellido, RUT, situación de la membresía)
SOCIOS = [
    ("sofia", "Sofía", "Espinoza", "15234567-4", "activa"),
    ("rebeca", "Rebeca", "Díaz", "16345678-8", "vencida"),
    ("abigail", "Abigail", "Muñoz", "17456789-1", "congelada"),
    ("angie", "Angie", "Mora", "18567890-3", "por_vencer"),
    ("maria", "María", "Cardozo", "19678901-4", "sin_membresia"),
    ("iara", "Iara", "Anderson", "20789012-K", "activa"),
    ("gabriela", "Gabriela", "Romero", "21890123-9", "activa"),
]

# Permisos de Recepción: consultas, registro de pagos y gestión de membresías y reservas.
PERMISOS_RECEPCION = [
    "view_plan",
    "view_socio",
    "change_socio",
    "view_membresia",
    "change_membresia",
    "view_pago",
    "add_pago",
    "view_clase",
    "view_reserva",
    "change_reserva",
    "view_registroacceso",
]


class Command(BaseCommand):
    help = "Carga datos de prueba para FitLife."

    @transaction.atomic
    def handle(self, *args, **options):
        if Plan.objects.exists():
            self.stdout.write(
                self.style.WARNING("Los datos de prueba ya están cargados.")
            )
            return

        hoy = timezone.localdate()
        clave = os.environ.get("CLAVE_DEMO") or secrets.token_urlsafe(12)

        # ---- Personal ----
        User.objects.create_superuser(
            "admin", "admin@fitlife.cl", clave, first_name="Administración"
        )
        recepcion = User.objects.create_user(
            "recepcion",
            "recepcion@fitlife.cl",
            clave,
            first_name="Recepción",
            is_staff=True,
        )
        grupo, _ = Group.objects.get_or_create(name="Recepción")
        grupo.permissions.set(
            Permission.objects.filter(codename__in=PERMISOS_RECEPCION)
        )
        recepcion.groups.add(grupo)

        # ---- Planes ----
        planes = {
            n: Plan.objects.create(nombre=n, precio=p, duracion_dias=d, descripcion=t)
            for n, p, d, t in PLANES
        }

        # ---- Socios: cada membresía se origina en un pago ----
        socios = {}
        for usuario, nombre, apellido, rut, situacion in SOCIOS:
            user = User.objects.create_user(
                usuario,
                f"{usuario}@live.cl",
                clave,
                first_name=nombre,
                last_name=apellido,
            )
            socio = Socio.objects.create(
                usuario=user,
                rut=rut,
                telefono="+56911112222",
            )
            socios[usuario] = socio
            if situacion == "sin_membresia":
                continue
            pago = Pago.objects.create(
                socio=socio, plan=planes["Mensual"], medio=Pago.Medio.DEBITO
            )
            m = pago.membresia
            if (
                situacion == "vencida"
            ):  # fechas anteriores para simular un plan vencido
                m.fecha_inicio, m.fecha_fin = (
                    hoy - timedelta(days=40),
                    hoy - timedelta(days=11),
                )
                m.save()
            elif situacion == "por_vencer":
                m.fecha_inicio, m.fecha_fin = (
                    hoy - timedelta(days=28),
                    hoy + timedelta(days=1),
                )
                m.save()
            elif situacion == "congelada":
                m.congelar()
                m.congelada_desde = hoy - timedelta(days=5)
                m.save()
        Membresia.vencer_caducadas()

        # ---- Clases: desde la próxima hora en punto, hasta dos días después ----
        base = timezone.localtime().replace(
            minute=0, second=0, microsecond=0
        ) + timedelta(hours=1)
        programa = [  # (nombre, instructor, sala, horas desde "base", cupo)
            # Cupo reducido para generar lista de espera.
            ("Zumba", "Paula", "Sala 1", 0, 3),
            ("HIIT", "José", "Sala 2", 2, 12),
            ("Funcional", "Camila", "Sala 1", 4, 10),
            ("Zumba", "Paula", "Sala 1", 24, 15),
            ("Pilates", "Laura", "Sala 2", 26, 10),
            ("HIIT", "José", "Sala 2", 48, 12),
        ]
        clases = [
            Clase.objects.create(
                nombre=n, instructor=i, sala=s, inicio=base + timedelta(hours=h), cupo=c
            )
            for n, i, s, h, c in programa
        ]

        # Zumba completa: 3 confirmadas y 1 en espera.
        for usuario in ["sofia", "iara", "gabriela", "angie"]:
            Reserva.reservar(clases[0], socios[usuario])
        Reserva.reservar(clases[1], socios["sofia"])

        # ---- Accesos del día: una entrada, una entrada con salida y dos rechazos ----
        for usuario in ["sofia", "angie", "angie", "rebeca"]:
            procesar_codigo(str(socios[usuario].codigo_qr))
        procesar_codigo("codigo-falso-123")

        self.stdout.write(
            self.style.SUCCESS(
                "Datos cargados. Correos para ingresar: "
                + ", ".join(User.objects.order_by("id").values_list("email", flat=True))
                + f" (clave: {clave})"
            )
        )
