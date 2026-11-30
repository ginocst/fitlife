"""
Registro de eventos de seguridad en los logs del servidor (journalctl -u gunicorn).
Las contraseñas nunca se registran.
"""

import logging

from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver

registro = logging.getLogger("fitlife.seguridad")


@receiver(user_login_failed)
def intento_fallido(sender, credentials, **kwargs):
    correo = credentials.get("email") or credentials.get("username", "")
    # %r escapa los saltos de línea e impide falsificar entradas del log.
    registro.warning(
        "Inicio de sesión fallido para el correo %r",
        str(correo)[:254],
    )
