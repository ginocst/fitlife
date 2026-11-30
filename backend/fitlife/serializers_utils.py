"""
Mixin que aplica en la API las validaciones del método clean() de cada modelo.
Django REST Framework no lo ejecuta automáticamente; el Django Admin sí.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class ValidarConModelo:
    def validate(self, attrs):
        attrs = super().validate(attrs)
        instancia = self.instance or self.Meta.model()
        for campo, valor in attrs.items():
            setattr(instancia, campo, valor)
        try:
            instancia.clean()
        except DjangoValidationError as e:
            raise serializers.ValidationError(
                e.message_dict if hasattr(e, "error_dict") else e.messages
            )
        return attrs
