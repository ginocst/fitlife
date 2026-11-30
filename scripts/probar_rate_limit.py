#!/usr/bin/env python3
"""
Envía solicitudes consecutivas y simultáneas para comprobar el throttling de API Gateway.
Ejecutar únicamente contra una API propia o autorizada. Usa solo la librería estándar.

    python3 scripts/probar_rate_limit.py https://6v3r9fmlq7.execute-api.us-east-1.amazonaws.com/api/salud
    python3 scripts/probar_rate_limit.py https://6v3r9fmlq7.execute-api.us-east-1.amazonaws.com/api/salud -n 60 -c 20
"""

import argparse
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


def pedir(url, numero, inicio):
    try:
        with urllib.request.urlopen(url, timeout=10) as respuesta:
            estado = respuesta.status
    except urllib.error.HTTPError as error:
        estado = error.code
    except (urllib.error.URLError, TimeoutError):
        estado = "sin conexión"
    return numero, time.perf_counter() - inicio, estado


def mostrar(titulo, resultados):
    print(f"\n== {titulo} ==")
    for numero, segundos, estado in sorted(resultados):
        print(f"  #{numero:<3} t={segundos:6.2f}s  HTTP {estado}")
    print("  Resumen:", dict(Counter(estado for _, _, estado in resultados)))


def main():
    parser = argparse.ArgumentParser(description="Prueba de rate limit.")
    parser.add_argument("url", help="URL completa, por ejemplo https://.../api/salud")
    parser.add_argument("-n", type=int, default=30, help="solicitudes de la ráfaga (máx. 200)")
    parser.add_argument("-c", type=int, default=15, help="solicitudes simultáneas (máx. 50)")
    args = parser.parse_args()
    if not args.url.startswith(("http://", "https://")):
        parser.error("La URL debe comenzar con http:// o https://")
    n, c = min(max(args.n, 1), 200), min(max(args.c, 1), 50)

    # 1) Dentro del límite: una solicitud por segundo.
    inicio = time.perf_counter()
    lentas = []
    for i in range(1, 6):
        lentas.append(pedir(args.url, i, inicio))
        time.sleep(1)
    mostrar("1. Ritmo normal: 1 solicitud por segundo", lentas)

    print("\nEsperando 5 segundos para que se recupere la capacidad de ráfaga...")
    time.sleep(5)

    # 2) Sobre el límite: solicitudes simultáneas.
    inicio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=c) as grupo:
        rafaga = list(grupo.map(lambda i: pedir(args.url, i, inicio), range(1, n + 1)))
    mostrar(f"2. Ráfaga: {n} solicitudes, {c} a la vez", rafaga)


if __name__ == "__main__":
    main()
