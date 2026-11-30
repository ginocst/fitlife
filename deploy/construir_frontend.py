#!/usr/bin/env python3
"""
Prepara el frontend para producción usando solo la librería estándar.

    python3 deploy/construir_frontend.py \
        --api-url https://6v3r9fmlq7.execute-api.us-east-1.amazonaws.com \
        --recursos-url https://fitlife-eva4.s3.us-east-1.amazonaws.com/publico/recursos

Genera:
    dist/sitio/                HTML y JavaScript con las URL configuradas
    dist/nginx-frontend.conf   configuración de Nginx con cabeceras de seguridad

Sin --recursos-url, los CSS, imágenes y fuentes se sirven desde el propio sitio.
"""

import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent


def url_valida(texto):
    partes = urlsplit(texto)
    prohibidos = set(" \"';{}<>\n")
    if partes.scheme not in ("http", "https") or not partes.netloc or prohibidos & set(texto):
        raise argparse.ArgumentTypeError(f"URL no válida: {texto}")
    return texto.rstrip("/")


def origen(url):
    partes = urlsplit(url)
    return f"{partes.scheme}://{partes.netloc}"


def configuracion_nginx(api_url, recursos_url):
    recursos = f" {origen(recursos_url)}" if recursos_url else ""
    csp = "; ".join(
        [
            "default-src 'self'",
            "script-src 'self'",
            f"style-src 'self'{recursos}",
            f"font-src 'self'{recursos}",
            f"img-src 'self' blob:{recursos}",
            f"connect-src 'self' {origen(api_url)}",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]
    )
    return f"""# Generado por deploy/construir_frontend.py
server {{
    listen 80 default_server;
    server_name _;
    server_tokens off;  # oculta la versión de Nginx

    root /var/www/fitlife;
    index index.html;
    error_page 404 /404.html;

    # Cabeceras de seguridad
    add_header Content-Security-Policy "{csp}" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "no-referrer" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
    add_header Cross-Origin-Opener-Policy "same-origin" always;
    add_header Cross-Origin-Resource-Policy "same-origin" always;
    add_header Cache-Control "no-cache" always;

    # El sitio estático admite solo lectura
    if ($request_method !~ ^(GET|HEAD)$) {{
        return 405;
    }}

    location / {{
        try_files $uri $uri/ =404;
    }}

    access_log /var/log/nginx/fitlife_access.log;
    error_log /var/log/nginx/fitlife_error.log;
}}
"""


def main():
    parser = argparse.ArgumentParser(description="Construye el frontend de FitLife.")
    parser.add_argument("--api-url", required=True, type=url_valida)
    parser.add_argument("--recursos-url", type=url_valida)
    args = parser.parse_args()

    salida = RAIZ / "dist"
    sitio = salida / "sitio"
    shutil.rmtree(salida, ignore_errors=True)
    ignorar = shutil.ignore_patterns("recursos") if args.recursos_url else None
    shutil.copytree(RAIZ / "frontend", sitio, ignore=ignorar)

    config = {"API_URL": args.api_url, "ZONA_HORARIA": "America/Santiago"}
    (sitio / "js" / "config.js").write_text(
        f"window.FITLIFE = {json.dumps(config, indent=2)};\n", encoding="utf-8"
    )

    if args.recursos_url:
        for pagina in sitio.glob("*.html"):
            html = pagina.read_text(encoding="utf-8")
            for ruta in ('"/recursos/', '"recursos/'):
                html = html.replace(ruta, f'"{args.recursos_url}/')
            pagina.write_text(html, encoding="utf-8")

    (salida / "nginx-frontend.conf").write_text(
        configuracion_nginx(args.api_url, args.recursos_url), encoding="utf-8"
    )
    print(f"Sitio:  {sitio}\nNginx:  {salida / 'nginx-frontend.conf'}")


if __name__ == "__main__":
    main()
