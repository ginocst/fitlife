"""Configuración de la aplicación. verbose_name define su título en el Django Admin."""

from django.apps import AppConfig


class ClasesConfig(AppConfig):
    name = "clases"
    verbose_name = "Clases grupales"
