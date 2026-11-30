"""Variables disponibles en las plantillas del Django Admin."""

from django.conf import settings


def frontend(request):
    return {"FRONTEND_URL": settings.FRONTEND_URL}
