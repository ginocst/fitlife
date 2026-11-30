"""
Rutas del backend.
    /admin/           Django Admin
    /api/...          API REST
    /api/docs/        documentación interactiva (Swagger UI), con el esquema en /api/schema/
    /qr/<uuid>.svg    código QR mostrado en el Django Admin

El sitio web se encuentra en frontend/ y se sirve desde otro servidor.
"""

from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accesos import api as accesos_api
from clases import api as clases_api
from membresias import api as membresias_api
from membresias import auth_api
from membresias import views as membresias_views

from . import api, views

# El router genera las rutas CRUD de cada ViewSet.
# Las rutas se aceptan con o sin "/" final, ya que API Gateway puede omitirla al reenviar.
router = DefaultRouter()
router.trailing_slash = "/?"  # el parámetro trailing_slash del constructor solo admite True o False
router.register("planes", membresias_api.PlanViewSet)
router.register("socios", membresias_api.SocioViewSet)
router.register("membresias", membresias_api.MembresiaViewSet)
router.register("pagos", membresias_api.PagoViewSet)
router.register("clases", clases_api.ClaseViewSet)
router.register("reservas", clases_api.ReservaViewSet)
router.register("accesos", accesos_api.RegistroAccesoViewSet)


def ruta_api(ruta, vista, nombre):
    return re_path(rf"^api/{ruta}/?$", vista, name=nombre)


urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("qr/<uuid:codigo>.svg", membresias_views.qr_svg, name="qr_socio"),
    # Django Admin
    path("admin/", admin.site.urls),
    # Autenticación JWT
    ruta_api("auth/token", auth_api.IniciarSesionView.as_view(), "api_token"),
    ruta_api("auth/token/refrescar", auth_api.RenovarSesionView.as_view(), "api_refrescar"),
    ruta_api("auth/logout", auth_api.CerrarSesionView.as_view(), "api_logout"),
    ruta_api("auth/registro", auth_api.registro, "api_registro"),
    ruta_api("auth/yo", auth_api.yo, "api_yo"),
    # API REST
    ruta_api("salud", api.salud, "api_salud"),
    ruta_api("documentos/reglamento", api.reglamento, "api_reglamento"),
    ruta_api("mi-panel", membresias_api.mi_panel, "api_mi_panel"),
    ruta_api("mi-qr", membresias_api.mi_qr, "api_mi_qr"),
    ruta_api("accesos/validar", accesos_api.validar_codigo, "api_validar"),
    ruta_api("dashboard", accesos_api.dashboard, "api_dashboard"),
    ruta_api("aforo", accesos_api.aforo_publico, "api_aforo"),
    # Documentación (activa según API_DOCS)
    ruta_api("schema", SpectacularAPIView.as_view(), "api_esquema"),
    ruta_api("docs", SpectacularSwaggerView.as_view(url_name="api_esquema"), "api_docs"),
    path("api/", include(router.urls)),
]

handler404 = "fitlife.views.no_encontrado"
handler500 = "fitlife.views.error_interno"
