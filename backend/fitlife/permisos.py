"""
Roles y permisos.
    Socio          usuario con perfil Socio: consulta su panel y reserva clases.
    Recepción      personal del grupo "Recepción": valida accesos, consulta el aforo y usa
                   el admin con permisos limitados.
    Administrador  superusuario con acceso completo.

La API identifica al usuario mediante JWT y aplica los mismos permisos que el Django Admin
(ver, agregar, cambiar y eliminar).
"""

from django.conf import settings
from django.http import Http404
from rest_framework.permissions import (
    SAFE_METHODS,
    BasePermission,
    DjangoModelPermissions,
    IsAdminUser,
)


def es_socio(user):
    return user.is_authenticated and hasattr(user, "socio")


# API (DRF)
class EsSocio(BasePermission):
    message = "Solo los socios pueden realizar esta acción."

    def has_permission(self, request, view):
        return es_socio(request.user)


# Personal con el permiso correspondiente del modelo, igual que en el admin.
PersonalConPermiso = IsAdminUser & DjangoModelPermissions


class LecturaSocioEscrituraPersonal(BasePermission):
    """Lectura para usuarios autenticados; escritura para personal con permiso."""

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return PersonalConPermiso().has_permission(request, view)


class LecturaPublicaEscrituraPersonal(LecturaSocioEscrituraPersonal):
    """Lectura pública; escritura para personal con permiso."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return super().has_permission(request, view)


class DocumentacionActiva(BasePermission):
    """Publica la documentación solo si API_DOCS está activo; en caso contrario responde 404."""

    def has_permission(self, request, view):
        if not settings.API_DOCS:
            raise Http404
        return True


class PuedeCambiar(BasePermission):
    """
    Exige el permiso "change" en acciones POST que modifican un registro, como congelar
    una membresía. DjangoModelPermissions exigiría el permiso "add" por tratarse de un POST.
    """

    def has_permission(self, request, view):
        meta = view.queryset.model._meta
        return request.user.is_staff and request.user.has_perm(
            f"{meta.app_label}.change_{meta.model_name}"
        )
