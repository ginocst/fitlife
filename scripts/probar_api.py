#!/usr/bin/env python3
"""
Prueba la API y muestra evidencias de códigos HTTP, JWT, JSON, CRUD y autorización.
Crea un plan temporal y lo elimina al finalizar. Usa solo la librería estándar.

    python3 scripts/probar_api.py https://6v3r9fmlq7.execute-api.us-east-1.amazonaws.com --correo admin@fitlife.cl --socio sofia@live.cl

La contraseña se solicita por teclado o se toma de la variable CLAVE_DEMO.
"""

import argparse
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.request

fallos = []


def recortar(valor):
    """Oculta los tokens y abrevia las respuestas extensas antes de mostrarlas."""
    if isinstance(valor, dict):
        return {
            k: (v[:12] + "...(oculto)" if k in ("access", "refresh") else
                "********" if k.startswith("password") else recortar(v))
            for k, v in valor.items()
        }
    if isinstance(valor, list):
        return [recortar(v) for v in valor[:2]] + (["..."] if len(valor) > 2 else [])
    return valor


class Cliente:
    def __init__(self, base, pausa):
        self.base, self.pausa = base.rstrip("/"), pausa

    def pedir(self, titulo, esperado, metodo, ruta, cuerpo=None, token=None):
        encabezados = {"Accept": "application/json"}
        if cuerpo is not None:
            encabezados["Content-Type"] = "application/json"
        if token:
            encabezados["Authorization"] = f"Bearer {token}"
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        for intento in range(5):
            time.sleep(self.pausa + intento)  # respeta el límite de solicitudes
            peticion = urllib.request.Request(
                self.base + ruta, data=datos, headers=encabezados, method=metodo
            )
            try:
                with urllib.request.urlopen(peticion, timeout=15) as r:
                    estado, texto = r.status, r.read()
            except urllib.error.HTTPError as e:
                estado, texto = e.code, e.read()
            if estado != 429:
                break
        try:
            respuesta = json.loads(texto) if texto else None
        except json.JSONDecodeError:
            respuesta = texto[:120].decode(errors="replace")
        ok = estado == esperado
        if not ok:
            fallos.append(titulo)
        print(f"\n[{'OK' if ok else 'FALLO'}] {titulo}")
        print(f"  {metodo} {ruta}  ->  HTTP {estado} (esperado {esperado})")
        if cuerpo is not None:
            print("  Enviado: ", json.dumps(recortar(cuerpo), ensure_ascii=False))
        if respuesta is not None:
            print("  Recibido:", json.dumps(recortar(respuesta), ensure_ascii=False)[:400])
        return respuesta if isinstance(respuesta, (dict, list)) else {}


def main():
    parser = argparse.ArgumentParser(description="Pruebas de la API de FitLife.")
    parser.add_argument("url", help="URL base de API Gateway (o http://127.0.0.1:8001)")
    parser.add_argument("--correo", default="admin@fitlife.cl", help="correo de un administrador")
    parser.add_argument("--socio", help="correo de un socio, para probar la autorización")
    parser.add_argument("--pausa", type=float, default=0.6, help="segundos entre solicitudes")
    args = parser.parse_args()
    if not args.url.startswith(("http://", "https://")):
        parser.error("La URL debe comenzar con http:// o https://")
    clave = os.environ.get("CLAVE_DEMO") or getpass.getpass(f"Contraseña de {args.correo}: ")
    api = Cliente(args.url, args.pausa)

    api.pedir("Salud del backend y la base (público)", 200, "GET", "/api/salud")
    api.pedir("Listado público de planes", 200, "GET", "/api/planes/")
    api.pedir("Sin token: rechazado", 401, "GET", "/api/socios/")
    api.pedir("Token falso: rechazado", 401, "GET", "/api/socios/", token="no-es-un-token")
    api.pedir("Contraseña incorrecta", 401, "POST", "/api/auth/token/",
              {"email": args.correo, "password": "incorrecta-a-proposito"})
    tokens = api.pedir("Inicio de sesión: entrega JWT", 200, "POST", "/api/auth/token/",
                       {"email": args.correo, "password": clave})
    if "access" not in tokens:
        sys.exit("\nNo se obtuvo el token: revisa el correo y la contraseña.")
    token = tokens["access"]
    api.pedir("Quién soy (con token)", 200, "GET", "/api/auth/yo/", token=token)

    plan = {"nombre": f"Plan prueba {int(time.time())}", "precio": 1000, "duracion_dias": 7}
    creado = api.pedir("CRUD 1: crear (POST)", 201, "POST", "/api/planes/", plan, token)
    api.pedir("Validación: datos inválidos", 400, "POST", "/api/planes/",
              {"nombre": "", "precio": -5, "duracion_dias": 0}, token)
    if "id" in creado:
        ruta = f"/api/planes/{creado['id']}/"
        api.pedir("CRUD 2: leer (GET)", 200, "GET", ruta, token=token)
        api.pedir("CRUD 3: reemplazar (PUT)", 200, "PUT", ruta,
                  {**plan, "precio": 2000, "descripcion": "Editado", "activo": True}, token)
        api.pedir("CRUD 4: modificar (PATCH)", 200, "PATCH", ruta, {"activo": False}, token)
        api.pedir("CRUD 5: eliminar (DELETE)", 204, "DELETE", ruta, token=token)
        api.pedir("Ya no existe", 404, "GET", ruta, token=token)
    api.pedir("Parámetro mal escrito", 400, "GET", "/api/accesos/?fecha=ayer", token=token)

    if args.socio:
        t = api.pedir("Inicio de sesión como socio", 200, "POST", "/api/auth/token/",
                      {"email": args.socio, "password": clave})
        socio = t.get("access")
        api.pedir("Autorización: un socio no ve a otros socios", 403, "GET", "/api/socios/", token=socio)
        api.pedir("Autorización: un socio no crea planes", 403, "POST", "/api/planes/", plan, socio)
        api.pedir("El socio ve su propio panel", 200, "GET", "/api/mi-panel/", token=socio)

    nuevo = api.pedir("Renovar el token", 200, "POST", "/api/auth/token/refrescar/",
                      {"refresh": tokens["refresh"]})
    api.pedir("El refresh ya usado queda anulado", 401, "POST", "/api/auth/token/refrescar/",
              {"refresh": tokens["refresh"]})
    api.pedir("Cerrar sesión", 200, "POST", "/api/auth/logout/", {"refresh": nuevo.get("refresh")})
    api.pedir("Tras cerrar sesión no se puede renovar", 401, "POST", "/api/auth/token/refrescar/",
              {"refresh": nuevo.get("refresh")})

    print("\n" + ("Todas las pruebas pasaron." if not fallos else f"Fallaron: {fallos}"))
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
