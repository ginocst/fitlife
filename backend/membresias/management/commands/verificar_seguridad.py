"""
Muestra las evidencias de seguridad del sistema sin modificar datos:

    1. Algoritmo de hash configurado y uso de salt.
    2. Contraseñas almacenadas, con los hashes truncados.
    3. Cifrado TLS de la conexión con PostgreSQL.
    4. Cifrado, acceso público, versionado y política del bucket S3 definido en el .env.
"""

import secrets
from collections import Counter

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.contrib.auth.hashers import check_password, get_hasher, make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection


def recortar(hash_completo):
    """Trunca el hash para mostrar su estructura sin exponer el valor completo."""
    partes = hash_completo.split("$")
    partes[-1] = partes[-1][:10] + "..."
    return "$".join(partes)


class Command(BaseCommand):
    help = "Muestra evidencias de hashing, TLS y seguridad de S3."

    def titulo(self, texto):
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n== {texto} =="))

    def handle(self, *args, **options):
        self.contrasenas()
        self.base_de_datos()
        self.bucket()

    def contrasenas(self):
        self.titulo("1. Hasher de contraseñas")
        for i, ruta in enumerate(settings.PASSWORD_HASHERS):
            uso = "(nuevas contraseñas)" if i == 0 else "(solo para validar antiguas)"
            self.stdout.write(f"  {ruta.rsplit('.', 1)[-1]} {uso}")
        self.stdout.write(f"  Algoritmo activo: {get_hasher().algorithm}")

        self.stdout.write("\n  La misma frase hasheada dos veces (cambia el salt):")
        frase = secrets.token_urlsafe(16)  # texto aleatorio para la demostración
        a, b = make_password(frase), make_password(frase)
        self.stdout.write(f"    {recortar(a)}\n    {recortar(b)}")
        self.stdout.write(f"    ¿Son iguales?              {a == b}")
        self.stdout.write(f"    Verificar la frase correcta: {check_password(frase, a)}")
        self.stdout.write(f"    Verificar una incorrecta:    {check_password(frase[::-1], a)}")

        self.titulo("2. Contraseñas guardadas en la tabla auth_user")
        conteo = Counter()
        for usuario in User.objects.order_by("username"):
            conteo[usuario.password.split("$", 1)[0]] += 1
            self.stdout.write(f"  {usuario.username:<12} {recortar(usuario.password)}")
        self.stdout.write(f"  Resumen por algoritmo: {dict(conteo)}")

    def base_de_datos(self):
        self.titulo("3. Conexión con PostgreSQL")
        datos = connection.settings_dict
        self.stdout.write(f"  Servidor: {datos['HOST']}:{datos['PORT']}")
        self.stdout.write(f"  sslmode:  {datos['OPTIONS'].get('sslmode')}")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid()"
            )
            ssl, version, cifrado = cursor.fetchone()
        if ssl:
            self.stdout.write(self.style.SUCCESS(f"  Cifrada: sí, {version}, {cifrado}"))
        else:
            self.stdout.write(self.style.WARNING("  Cifrada: NO (normal solo en local)"))

    def bucket(self):
        self.titulo("4. Bucket S3")
        if not settings.S3_BUCKET:
            self.stdout.write("  S3_BUCKET no está definido (entorno local).")
            return
        import boto3

        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        consultas = [
            ("Cifrado", s3.get_bucket_encryption, "ServerSideEncryptionConfiguration"),
            ("Block Public Access", s3.get_public_access_block, "PublicAccessBlockConfiguration"),
            ("Versionado", s3.get_bucket_versioning, "Status"),
            ("Política", s3.get_bucket_policy_status, "PolicyStatus"),
        ]
        self.stdout.write(f"  Bucket: {settings.S3_BUCKET}")
        for nombre, consulta, campo in consultas:
            try:
                valor = consulta(Bucket=settings.S3_BUCKET).get(campo, "no activado")
            except (BotoCoreError, ClientError) as e:
                valor = f"no se pudo consultar: {e}"
            self.stdout.write(f"  {nombre}: {valor}")
