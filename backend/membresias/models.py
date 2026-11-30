"""
Modelos de membresías.
    Usuario 1 ---- 1 Socio
    Plan    1 ---- N Membresia
    Socio   1 ---- N Membresia
    Socio   1 ---- N Pago

Reglas de negocio:
    - Un pago crea una membresía o extiende la vigente (Membresia.renovar_o_crear).
    - Una membresía activa con la fecha de fin superada se marca como vencida.
    - Una membresía congelada recupera esos días al reactivarse.
"""

import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from .validators import normalizar_rut, validar_rut


class Plan(models.Model):
    """Plan comercializado por el gimnasio (mensual, trimestral, anual, etc.)."""

    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField(blank=True)
    precio = models.PositiveIntegerField(help_text="ej: 25000.")
    duracion_dias = models.PositiveIntegerField(
        "duración (días)", help_text="Días de vigencia que entrega el plan."
    )
    activo = models.BooleanField(
        default=True, help_text="Solo los planes activos se ofrecen a la venta."
    )

    class Meta:
        ordering = ["precio"]
        verbose_name_plural = "planes"

    def __str__(self):
        return self.nombre


class Socio(models.Model):
    """Perfil de cliente asociado de forma única a una cuenta de usuario."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="socio"
    )
    rut = models.CharField("RUT", max_length=12, unique=True, validators=[validar_rut])
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    # Contenido del QR: UUID único e indexado.
    codigo_qr = models.UUIDField(
        "código QR", default=uuid.uuid4, unique=True, editable=False
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["usuario__first_name", "usuario__last_name"]

    def __str__(self):
        return self.usuario.get_full_name() or self.usuario.username

    def clean(self):
        # Formato uniforme para que la restricción de unicidad sea efectiva.
        self.rut = normalizar_rut(self.rut)

    def membresia_actual(self):
        """Membresía con la fecha de fin más lejana, o None."""
        return self.membresias.order_by("-fecha_fin").first()

    def membresia_vigente(self):
        """Membresía que permite ingresar y reservar hoy, o None."""
        hoy = timezone.localdate()
        return self.membresias.filter(
            estado=Membresia.Estado.ACTIVA, fecha_inicio__lte=hoy, fecha_fin__gte=hoy
        ).first()


class Membresia(models.Model):
    """Periodo durante el cual un socio puede utilizar el gimnasio."""

    # Estados de la membresía.
    class Estado(models.TextChoices):
        ACTIVA = "ACTIVA", "Activa"
        VENCIDA = "VENCIDA", "Vencida"
        CONGELADA = "CONGELADA", "Congelada"

    socio = models.ForeignKey(
        Socio, on_delete=models.CASCADE, related_name="membresias"
    )
    plan = models.ForeignKey(
        Plan, on_delete=models.PROTECT
    )  # PROTECT impide eliminar un plan con ventas.
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField(help_text="Último día en que la membresía es válida.")
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.ACTIVA
    )
    congelada_desde = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha_fin"]
        verbose_name = "membresía"
        verbose_name_plural = "membresías"

    def __str__(self):
        return f"{self.socio} - {self.plan} ({self.get_estado_display()})"

    def clean(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError(
                {"fecha_fin": "La fecha de fin no puede ser anterior a la de inicio."}
            )

    # Consultas
    @property
    def estado_actual(self):
        """Estado vigente a la fecha, incluso si el vencimiento aún no se ha registrado."""
        if self.estado == self.Estado.ACTIVA and self.fecha_fin < timezone.localdate():
            return self.Estado.VENCIDA
        return self.estado

    @property
    def dias_restantes(self):
        return max((self.fecha_fin - timezone.localdate()).days + 1, 0)

    # Reglas de negocio
    @classmethod
    def vencer_caducadas(cls):
        """Marca como vencidas las membresías activas caducadas y devuelve la cantidad."""
        return cls.objects.filter(
            estado=cls.Estado.ACTIVA, fecha_fin__lt=timezone.localdate()
        ).update(estado=cls.Estado.VENCIDA)

    @classmethod
    def renovar_o_crear(cls, socio, plan):
        """
        Aplica un plan pagado: extiende la membresía activa o congelada vigente;
        si no existe, crea una nueva a partir de hoy.
        """
        hoy = timezone.localdate()
        vigente = socio.membresias.filter(
            estado__in=[cls.Estado.ACTIVA, cls.Estado.CONGELADA], fecha_fin__gte=hoy
        ).first()
        if vigente:
            vigente.fecha_fin += timedelta(days=plan.duracion_dias)
            vigente.plan = plan
            vigente.save(update_fields=["fecha_fin", "plan"])
            return vigente
        # fecha_fin es inclusiva: un plan de 30 días que inicia hoy termina en hoy + 29.
        return cls.objects.create(
            socio=socio,
            plan=plan,
            fecha_inicio=hoy,
            fecha_fin=hoy + timedelta(days=plan.duracion_dias - 1),
        )

    def congelar(self):
        """Cambia el estado de activa a congelada."""
        if self.estado_actual != self.Estado.ACTIVA:
            raise ValueError("Solo se puede congelar una membresía activa.")
        self.estado = self.Estado.CONGELADA
        self.congelada_desde = timezone.localdate()
        self.save(update_fields=["estado", "congelada_desde"])

    def descongelar(self):
        """Reactiva la membresía y suma a la fecha de fin los días congelados."""
        if self.estado != self.Estado.CONGELADA:
            raise ValueError("La membresía no está congelada.")
        dias = (
            (timezone.localdate() - self.congelada_desde).days
            if self.congelada_desde
            else 0
        )
        self.fecha_fin += timedelta(days=dias)
        self.estado = self.Estado.ACTIVA
        self.congelada_desde = None
        self.save(update_fields=["fecha_fin", "estado", "congelada_desde"])


class Pago(models.Model):
    """Pago de un socio. Al crearse, genera o renueva su membresía."""

    # Medios de pago.
    class Medio(models.TextChoices):
        EFECTIVO = "EFECTIVO", "Efectivo"
        DEBITO = "DEBITO", "Débito"
        CREDITO = "CREDITO", "Crédito"
        TRANSFERENCIA = "TRANSFERENCIA", "Transferencia"

    socio = models.ForeignKey(
        Socio, on_delete=models.PROTECT, related_name="pagos"
    )  # PROTECT conserva el historial de pagos.
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    monto = models.PositiveIntegerField(
        blank=True, help_text="Si se deja vacío, se usa el precio del plan actualmente."
    )
    medio = models.CharField(max_length=15, choices=Medio.choices, default=Medio.DEBITO)
    fecha = models.DateTimeField(default=timezone.now)
    membresia = models.ForeignKey(
        Membresia,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="pagos",
    )

    class Meta:
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.socio} - {self.plan} - ${self.monto}"

    @transaction.atomic  # pago y membresía se guardan en una sola transacción
    def save(self, *args, **kwargs):
        if self.monto is None:
            self.monto = self.plan.precio
        if self.pk is None:  # la membresía se modifica solo al crear el pago
            self.membresia = Membresia.renovar_o_crear(self.socio, self.plan)
        super().save(*args, **kwargs)

    @transaction.atomic
    def delete(self, *args, **kwargs):
        """Anula el pago y descuenta de la membresía los días que había agregado."""
        membresia = self.membresia
        resultado = super().delete(*args, **kwargs)
        if membresia:
            membresia.fecha_fin -= timedelta(days=self.plan.duracion_dias)
            if membresia.fecha_fin < membresia.fecha_inicio:
                membresia.delete()  # la membresía no conserva días de otros pagos
            else:
                membresia.save(update_fields=["fecha_fin"])
        return resultado
