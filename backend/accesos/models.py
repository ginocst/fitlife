"""
Modelo de accesos.
    Socio 1 ---- N RegistroAcceso

Registra cada lectura del QR, incluidos los accesos denegados y su motivo, para
auditoría y para el panel de aforo.
"""

from django.db import models
from django.utils import timezone

from membresias.models import Socio


class RegistroAcceso(models.Model):
    # Opciones de tipo de movimiento y resultado.
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"

    class Resultado(models.TextChoices):
        PERMITIDO = "PERMITIDO", "Permitido"
        DENEGADO = "DENEGADO", "Denegado"

    # SET_NULL conserva el historial si se elimina el socio.
    socio = models.ForeignKey(
        Socio, on_delete=models.SET_NULL, null=True, blank=True, related_name="accesos"
    )
    codigo = models.CharField(
        max_length=64, help_text="Texto leído del QR, tal como llegó."
    )
    tipo = models.CharField(max_length=7, choices=Tipo.choices, default=Tipo.ENTRADA)
    resultado = models.CharField(max_length=9, choices=Resultado.choices)
    motivo = models.CharField(max_length=120, blank=True)
    fecha_hora = models.DateTimeField(default=timezone.now)
    tiempo_ms = models.FloatField(
        default=0, help_text="Milisegundos que tardó la validación."
    )

    class Meta:
        ordering = ["-fecha_hora"]
        verbose_name = "registro de acceso"
        verbose_name_plural = "registros de acceso"
        # Índice para consultar el último movimiento de un socio.
        indexes = [models.Index(fields=["socio", "fecha_hora"])]

    def __str__(self):
        return f"{timezone.localtime(self.fecha_hora):%d/%m/%y %H:%M} {self.socio or self.codigo} {self.tipo} {self.resultado}"
