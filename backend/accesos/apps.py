"""Configuración de la aplicación. verbose_name define su título en el Django Admin."""
from django.apps import AppConfig


class AccesosConfig(AppConfig):
    name = 'accesos'
    verbose_name = 'Control de acceso'