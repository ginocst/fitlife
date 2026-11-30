"""
Sube a Amazon S3 los recursos del frontend y los documentos de la aplicación.

    frontend/recursos/            ->  s3://BUCKET/publico/recursos/
    backend/documentos_privados/  ->  s3://BUCKET/privado/documentos/

Usa las credenciales del rol IAM de la instancia. Los estáticos del Django Admin
se publican con collectstatic.
"""

import mimetypes
from pathlib import Path

import boto3
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

TIPOS = {
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
}


class Command(BaseCommand):
    help = "Sube recursos públicos y documentos privados al bucket S3."

    def handle(self, *args, **options):
        if not settings.S3_BUCKET:
            raise CommandError("Falta la variable S3_BUCKET en el archivo .env.")
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        backend = Path(settings.BASE_DIR)
        frontend = backend.parent / "frontend"  # carpeta hermana de backend/
        destinos = [
            (frontend / "recursos", "publico/recursos", "public, max-age=3600"),
            (backend / "documentos_privados", "privado/documentos", "private, no-store"),
        ]
        faltan = [str(carpeta) for carpeta, _, _ in destinos if not carpeta.is_dir()]
        if faltan:
            raise CommandError(f"No se encontró: {', '.join(faltan)}")
        total = 0
        for carpeta, prefijo, cache in destinos:
            for archivo in sorted(p for p in carpeta.rglob("*") if p.is_file()):
                clave = f"{prefijo}/{archivo.relative_to(carpeta).as_posix()}"
                tipo = (
                    TIPOS.get(archivo.suffix.lower())
                    or mimetypes.guess_type(archivo.name)[0]
                    or "application/octet-stream"
                )
                s3.upload_file(
                    str(archivo),
                    settings.S3_BUCKET,
                    clave,
                    ExtraArgs={"ContentType": tipo, "CacheControl": cache},
                )
                self.stdout.write(f"  s3://{settings.S3_BUCKET}/{clave}")
                total += 1
        self.stdout.write(self.style.SUCCESS(f"{total} archivo(s) subidos."))
