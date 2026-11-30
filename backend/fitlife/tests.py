"""
Pruebas automáticas de la API y de los requisitos de seguridad.
    python manage.py test
"""

from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group, Permission, User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from clases.models import Clase, Reserva
from membresias.models import Pago, Plan, Socio
from membresias.throttles import LimiteInicioSesion
from membresias.validators import validar_rut

CLAVE = "Clave-de-pruebas-2026"


def crear_socio(usuario, numero, plan=None):
    user = User.objects.create_user(usuario, f"{usuario}@ejemplo.cl", CLAVE)
    socio = Socio.objects.create(usuario=user, rut=f"{numero}-0")
    if plan:
        Pago.objects.create(socio=socio, plan=plan)
    return socio


@override_settings(
    API_GATEWAY_SECRET="",
    S3_BUCKET="",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class Base(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.plan = Plan.objects.create(nombre="Mensual", precio=29990, duracion_dias=30)
        cls.admin = User.objects.create_superuser("admin", "admin@ejemplo.cl", CLAVE)
        cls.recepcion = User.objects.create_user(
            "recepcion", "recepcion@ejemplo.cl", CLAVE, is_staff=True
        )
        grupo = Group.objects.create(name="Recepción")
        grupo.permissions.set(Permission.objects.filter(codename__in=["view_plan", "add_pago"]))
        cls.recepcion.groups.add(grupo)
        cls.sofia = crear_socio("sofia", 15234567, cls.plan)
        cls.iara = crear_socio("iara", 20789012, cls.plan)

    def setUp(self):
        cache.clear()

    def tokens(self, usuario, clave=CLAVE):
        datos = {"email": f"{usuario}@ejemplo.cl", "password": clave}
        r = self.client.post("/api/auth/token/", datos)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def entrar(self, usuario):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.tokens(usuario)['access']}")


class RutTests(Base):
    def test_acepta_cualquier_rut_con_el_formato_correcto(self):
        for rut in ["12.345.678-0", "12345678-9", "1.234.567-k", "11111111-2"]:
            with self.subTest(rut=rut):
                validar_rut(rut)  # no genera errores

    def test_rechaza_formatos_incorrectos(self):
        for rut in ["", "hola", "123456-7", "123456789-0", "12345678-X", "1234A678-5"]:
            with self.subTest(rut=rut), self.assertRaises(ValidationError):
                validar_rut(rut)


class ContrasenasTests(Base):
    def test_se_guarda_un_hash_argon2_y_no_el_texto(self):
        guardada = User.objects.get(username="sofia").password
        self.assertTrue(guardada.startswith("argon2$argon2id$"))
        self.assertNotIn(CLAVE, guardada)

    def test_el_salt_hace_distintos_dos_hashes_de_la_misma_clave(self):
        self.assertNotEqual(make_password(CLAVE), make_password(CLAVE))

    def test_un_hash_antiguo_se_actualiza_al_iniciar_sesion(self):
        usuario = self.sofia.usuario
        usuario.password = make_password(CLAVE, hasher="pbkdf2_sha256")
        usuario.save()
        self.tokens("sofia")
        usuario.refresh_from_db()
        self.assertTrue(usuario.password.startswith("argon2$"))


class JWTTests(Base):
    def test_sin_token_o_con_token_falso_responde_401(self):
        self.assertEqual(self.client.get("/api/clases/").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer falso")
        self.assertEqual(self.client.get("/api/clases/").status_code, 401)

    def test_la_sesion_del_admin_no_sirve_para_la_api(self):
        self.client.login(username="admin@ejemplo.cl", password=CLAVE)
        self.assertEqual(self.client.get("/api/socios/").status_code, 401)

    def test_credenciales_malas(self):
        r = self.client.post("/api/auth/token/", {"email": "sofia@ejemplo.cl", "password": "mala"})
        self.assertEqual(r.status_code, 401)

    def test_rotacion_y_cierre_de_sesion(self):
        primero = self.tokens("sofia")["refresh"]
        r = self.client.post("/api/auth/token/refrescar/", {"refresh": primero})
        self.assertEqual(r.status_code, 200)
        segundo = r.data["refresh"]
        r = self.client.post("/api/auth/token/refrescar/", {"refresh": primero})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": segundo}).status_code, 200)
        r = self.client.post("/api/auth/token/refrescar/", {"refresh": segundo})
        self.assertEqual(r.status_code, 401)

    def test_limite_de_intentos_de_inicio_de_sesion(self):
        datos = {"email": "sofia@ejemplo.cl", "password": "mala"}
        with patch.object(LimiteInicioSesion, "THROTTLE_RATES", {"login": "3/min"}):
            estados = [self.client.post("/api/auth/token/", datos).status_code for _ in range(4)]
        self.assertEqual(estados, [401, 401, 401, 429])

    def test_registro(self):
        datos = {
            "first_name": "Ana", "last_name": "Soto",
            "email": "ana@ejemplo.cl", "rut": "11.222.333-0",
            "password": "12345", "password2": "12345",
        }
        r = self.client.post("/api/auth/registro/", datos)
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data)
        datos["password"] = datos["password2"] = CLAVE
        r = self.client.post("/api/auth/registro/", datos)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("access", r.data)
        self.assertNotIn("password", r.data)
        r = self.client.post("/api/auth/registro/", {**datos, "email": "ANA@ejemplo.cl", "rut": "9.888.777-0"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_se_ingresa_con_el_correo_y_no_con_el_usuario(self):
        r = self.client.post("/api/auth/token/", {"email": "SOFIA@Ejemplo.cl", "password": CLAVE})
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/auth/token/", {"email": "sofia", "password": CLAVE})
        self.assertEqual(r.status_code, 401)
        r = self.client.post("/api/auth/token/", {"username": "sofia", "password": CLAVE})
        self.assertEqual(r.status_code, 400)

    def test_el_admin_se_abre_con_el_correo(self):
        datos = {"username": "admin@ejemplo.cl", "password": CLAVE}
        self.assertEqual(self.client.post("/admin/login/?next=/admin/", datos).status_code, 302)
        self.client.logout()
        r = self.client.post("/admin/login/", {**datos, "username": "admin"})
        self.assertContains(r, "Correo o contraseña incorrectos")

    def test_el_admin_no_repite_correos(self):
        self.client.force_login(self.admin)
        datos = {
            "username": "otra", "email": "Sofia@ejemplo.cl", "usable_password": "true",
            "password1": CLAVE, "password2": CLAVE,
            "socio-TOTAL_FORMS": "0", "socio-INITIAL_FORMS": "0",
        }
        r = self.client.post("/admin/auth/user/add/", datos)
        self.assertContains(r, "Ya existe un usuario con este correo.")
        r = self.client.post("/admin/auth/user/add/", {**datos, "email": "otra@ejemplo.cl"})
        self.assertEqual(r.status_code, 302)


class AutorizacionTests(Base):
    def test_un_socio_no_accede_a_funciones_del_personal(self):
        self.entrar("sofia")
        self.assertEqual(self.client.get("/api/socios/").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 403)
        r = self.client.post("/api/planes/", {"nombre": "X", "precio": 1, "duracion_dias": 1})
        self.assertEqual(r.status_code, 403)

    def test_un_socio_no_toca_reservas_ajenas(self):
        clase = Clase.objects.create(
            nombre="Zumba", instructor="P", inicio=timezone.now() + timedelta(days=1), cupo=5
        )
        ajena = Reserva.reservar(clase, self.iara)
        self.entrar("sofia")
        self.assertEqual(self.client.get("/api/reservas/").data, [])
        self.assertEqual(self.client.delete(f"/api/reservas/{ajena.pk}/").status_code, 404)

    def test_recepcion_respeta_sus_permisos(self):
        self.entrar("recepcion")
        r = self.client.post("/api/planes/", {"nombre": "X", "precio": 1, "duracion_dias": 1})
        self.assertEqual(r.status_code, 403)

    def test_mi_panel_y_mi_qr(self):
        self.entrar("sofia")
        panel = self.client.get("/api/mi-panel/")
        self.assertEqual(panel.data["codigo_qr"], str(self.sofia.codigo_qr))
        qr = self.client.get("/api/mi-qr/")
        self.assertEqual(qr["Content-Type"], "image/svg+xml")


class CrudYErroresTests(Base):
    def test_crud_completo_de_planes(self):
        self.entrar("admin")
        datos = {"nombre": "Semanal", "precio": 9990, "duracion_dias": 7}
        r = self.client.post("/api/planes/", datos)
        self.assertEqual(r.status_code, 201)
        ruta = f"/api/planes/{r.data['id']}/"
        self.assertEqual(self.client.put(ruta, {**datos, "precio": 1000}).status_code, 200)
        r = self.client.patch(ruta, {"activo": False})
        self.assertEqual((r.status_code, r.data["activo"]), (200, False))
        self.assertEqual(self.client.delete(ruta).status_code, 204)
        self.assertEqual(self.client.get(ruta).status_code, 404)

    def test_borrar_un_plan_vendido_responde_409(self):
        self.entrar("admin")
        self.assertEqual(self.client.delete(f"/api/planes/{self.plan.pk}/").status_code, 409)

    def test_datos_invalidos_responden_400_y_no_500(self):
        self.entrar("admin")
        for url in [
            "/api/accesos/?fecha=ayer",
            "/api/clases/?fecha=2026-13-45",
            "/api/reservas/?clase=abc",
            "/api/reservas/?clase=99999999999999999999",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 400)
        r = self.client.post("/api/planes/", {"nombre": "Y", "precio": 1, "duracion_dias": 99999999})
        self.assertEqual(r.status_code, 400)

    def test_la_ruta_funciona_sin_barra_final(self):
        self.assertEqual(self.client.get("/api/planes").status_code, 200)
        self.assertEqual(self.client.get("/api/aforo").status_code, 200)

    def test_rutas_desconocidas_responden_404_en_json(self):
        r = self.client.get("/api/no-existe/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r["Content-Type"], "application/json")


class InfraestructuraTests(Base):
    def test_salud(self):
        r = self.client.get("/api/salud")
        self.assertEqual(r.data, {"estado": "ok", "base_datos": "ok"})
        self.assertEqual(r["Cache-Control"], "no-store")

    def test_con_secreto_solo_se_entra_por_api_gateway(self):
        with self.settings(API_GATEWAY_SECRET="secreto-de-prueba"):
            self.assertEqual(self.client.get("/api/salud").status_code, 403)
            r = self.client.get("/api/salud", headers={"X-Origen-Gateway": "otro"})
            self.assertEqual(r.status_code, 403)
            r = self.client.get("/api/salud", headers={"X-Origen-Gateway": "secreto-de-prueba"})
            self.assertEqual(r.status_code, 200)

    def test_cors_solo_para_el_frontend(self):
        with self.settings(CORS_ALLOWED_ORIGINS=["http://frontend.test"]):
            r = self.client.get("/api/salud", headers={"Origin": "http://frontend.test"})
            self.assertEqual(r["Access-Control-Allow-Origin"], "http://frontend.test")
            r = self.client.get("/api/salud", headers={"Origin": "http://malo.test"})
            self.assertNotIn("Access-Control-Allow-Origin", r)

    def test_reglamento_exige_token(self):
        self.assertEqual(self.client.get("/api/documentos/reglamento/").status_code, 401)
        self.entrar("sofia")
        self.assertEqual(self.client.get("/api/documentos/reglamento/").status_code, 503)


class DocumentacionTests(Base):
    def test_publica_el_esquema_y_swagger_si_esta_activa(self):
        with self.settings(API_DOCS=True):
            r = self.client.get("/api/schema/?format=json")
            self.assertEqual(r.status_code, 200)
            rutas = r.json()["paths"]
            self.assertIn("/api/planes/{id}/", rutas)
            self.assertIn("email", r.json()["components"]["schemas"]["TokenPorCorreo"]["properties"])
            r = self.client.get("/api/docs/")
            self.assertContains(r, "swagger-ui")
            self.assertNotContains(r, "cdn.jsdelivr.net")  # archivos servidos por el proyecto

    def test_no_se_publica_si_esta_desactivada(self):
        with self.settings(API_DOCS=False):
            self.assertEqual(self.client.get("/api/schema/").status_code, 404)
            self.assertEqual(self.client.get("/api/docs/").status_code, 404)

    def test_la_documentacion_no_abre_los_endpoints(self):
        with self.settings(API_DOCS=True):
            self.assertEqual(self.client.get("/api/socios/").status_code, 401)

