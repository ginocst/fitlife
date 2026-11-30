"""Serializers de membresías: representación en JSON y validación de los datos recibidos."""

from uuid import uuid4

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from fitlife.serializers_utils import ValidarConModelo

from .models import Membresia, Pago, Plan, Socio
from .validators import normalizar_rut, validar_rut


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["id", "nombre", "descripcion", "precio", "duracion_dias", "activo"]
        extra_kwargs = {
            "precio": {"max_value": 100_000_000},
            "duracion_dias": {"min_value": 1, "max_value": 3650},
        }


class SocioSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="__str__", read_only=True)
    email = serializers.EmailField(source="usuario.email", read_only=True)
    estado_membresia = serializers.SerializerMethodField()
    vence = serializers.SerializerMethodField()

    class Meta:
        model = Socio
        fields = [
            "id",
            "nombre",
            "rut",
            "email",
            "telefono",
            "codigo_qr",
            "estado_membresia",
            "vence",
        ]

    def get_estado_membresia(self, obj) -> str:
        m = obj.membresia_actual()
        return m.estado_actual if m else "SIN_MEMBRESIA"

    def get_vence(self, obj) -> str:
        m = obj.membresia_actual()
        return m.fecha_fin.isoformat() if m else None


class MembresiaSerializer(ValidarConModelo, serializers.ModelSerializer):
    socio_nombre = serializers.CharField(source="socio.__str__", read_only=True)
    plan_nombre = serializers.CharField(source="plan.nombre", read_only=True)
    estado_actual = serializers.CharField(read_only=True)
    dias_restantes = serializers.IntegerField(read_only=True)

    class Meta:
        model = Membresia
        fields = [
            "id",
            "socio",
            "socio_nombre",
            "plan",
            "plan_nombre",
            "fecha_inicio",
            "fecha_fin",
            "estado",
            "estado_actual",
            "dias_restantes",
            "congelada_desde",
        ]
        # El estado cambia mediante las acciones de congelamiento o por vencimiento.
        read_only_fields = ["estado", "congelada_desde"]


class PagoSerializer(serializers.ModelSerializer):
    socio_nombre = serializers.CharField(source="socio.__str__", read_only=True)
    plan_nombre = serializers.CharField(source="plan.nombre", read_only=True)
    membresia_vence = serializers.DateField(
        source="membresia.fecha_fin", read_only=True
    )

    class Meta:
        model = Pago
        fields = [
            "id",
            "socio",
            "socio_nombre",
            "plan",
            "plan_nombre",
            "monto",
            "medio",
            "fecha",
            "membresia",
            "membresia_vence",
        ]
        read_only_fields = ["membresia"]
        extra_kwargs = {"monto": {"required": False, "max_value": 100_000_000}}

    def validate(self, attrs):
        # Un pago registrado no admite cambiar de socio ni de plan.
        if self.instance:
            for campo in ("socio", "plan"):
                if campo in attrs and attrs[campo] != getattr(self.instance, campo):
                    raise serializers.ValidationError(
                        {campo: "No se puede cambiar en un pago ya registrado."}
                    )
        return attrs


class RegistroSerializer(serializers.Serializer):
    """Registro de un socio: crea la cuenta de usuario y su perfil."""

    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    rut = serializers.CharField(max_length=12)
    telefono = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    password2 = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)

    def validate_email(self, valor):
        correo = valor.lower()
        if User.objects.filter(email__iexact=correo).exists():
            raise serializers.ValidationError("Ya existe una cuenta con este correo.")
        return correo

    def validate_rut(self, valor):
        try:
            validar_rut(valor)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages) from e
        rut = normalizar_rut(valor)
        if Socio.objects.filter(rut=rut).exists():
            raise serializers.ValidationError("Ya existe un socio con este RUT.")
        return rut

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password2"):
            raise serializers.ValidationError(
                {"password2": "Las contraseñas no coinciden."}
            )
        # Mismas reglas de contraseña que el Django Admin.
        usuario = User(
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
            email=attrs["email"],
        )
        try:
            validate_password(attrs["password"], user=usuario)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": e.messages}) from e
        return attrs

    @transaction.atomic  # usuario y perfil se crean en una sola transacción
    def create(self, validated_data):
        rut = validated_data.pop("rut")
        telefono = validated_data.pop("telefono", "")
        # Django exige un nombre de usuario; se genera porque el ingreso es con el correo.
        usuario = User.objects.create_user(  # almacena el hash de la contraseña
            username=f"socio-{uuid4().hex[:12]}", **validated_data
        )
        Socio.objects.create(usuario=usuario, rut=rut, telefono=telefono)
        return usuario
