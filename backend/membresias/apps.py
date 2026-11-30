"""Configuración de la aplicación. verbose_name define su título en el Django Admin."""

from django.apps import AppConfig


class MembresiasConfig(AppConfig):
    name = "membresias"
    verbose_name = "Membresías y pagos"

    def ready(self):
        from fitlife import auditoria  # noqa: F401  registra los intentos de acceso fallidos
