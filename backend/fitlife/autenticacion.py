"""Inicio de sesión con correo electrónico, tanto en la API como en el Django Admin."""

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User


class CorreoBackend(ModelBackend):
    """Identifica al usuario por su correo, sin distinguir mayúsculas. Hereda los permisos."""

    def authenticate(self, request, username=None, password=None, email=None, **kwargs):
        # El Django Admin entrega el correo como `username`; la API, como `email`.
        correo = (email or username or "").strip()
        if not correo or password is None:
            return None
        try:
            usuario = User.objects.get(email__iexact=correo)
        except User.DoesNotExist:
            # Calcula un hash igualmente: el tiempo de respuesta no revela si el correo existe.
            User().set_password(password)
            return None
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
