"""
AWS Lambda programada cada 7 horas con EventBridge: crea un snapshot manual de RDS,
elimina los antiguos generados por la función y notifica el resultado por SNS.
Complementa, sin reemplazar, los respaldos automáticos y la recuperación puntual de RDS.

Variables de entorno:
    DB_INSTANCE_ID  identificador de la instancia
    CONSERVAR       cantidad de snapshots propios que se mantienen (por defecto, 8)
    SNS_TOPIC_ARN   tema SNS para las notificaciones

Requisitos: Python 3.12 o superior, tiempo de espera de 1 minuto y rol LabRole en AWS Academy.
"""

import os
from datetime import UTC, datetime

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# Tiempos máximos de espera ante falta de respuesta de AWS.
ESPERAS = Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 3})
rds = boto3.client("rds", config=ESPERAS)
sns = boto3.client("sns", config=ESPERAS)


def avisar(asunto, mensaje):
    tema = os.environ.get("SNS_TOPIC_ARN")
    if tema:
        sns.publish(TopicArn=tema, Subject=asunto[:100], Message=mensaje)


def borrar_antiguos(instancia, prefijo, conservar):
    """Elimina los snapshots antiguos generados por esta función y conserva los más recientes."""
    paginas = rds.get_paginator("describe_db_snapshots").paginate(
        DBInstanceIdentifier=instancia, SnapshotType="manual"
    )
    propios = [
        s
        for pagina in paginas
        for s in pagina["DBSnapshots"]
        if s["DBSnapshotIdentifier"].startswith(prefijo) and s["Status"] == "available"
    ]
    propios.sort(key=lambda s: s["SnapshotCreateTime"], reverse=True)
    borrados = []
    for snapshot in propios[conservar:]:
        rds.delete_db_snapshot(DBSnapshotIdentifier=snapshot["DBSnapshotIdentifier"])
        borrados.append(snapshot["DBSnapshotIdentifier"])
    return borrados


def lambda_handler(event, context):
    instancia = os.environ["DB_INSTANCE_ID"]
    conservar = max(int(os.environ.get("CONSERVAR", "8")), 1)
    prefijo = f"{instancia}-7h-"
    nombre = f"{prefijo}{datetime.now(UTC):%Y%m%d-%H%M%S}"
    try:
        rds.create_db_snapshot(
            DBSnapshotIdentifier=nombre,
            DBInstanceIdentifier=instancia,
            Tags=[{"Key": "origen", "Value": "lambda-7h"}],
        )
        borrados = borrar_antiguos(instancia, prefijo, conservar)
    except ClientError as error:
        avisar(f"FitLife: FALLO el respaldo de {instancia}", str(error))
        raise  # marca la ejecución como fallida en CloudWatch
    avisar(
        f"FitLife: respaldo iniciado ({instancia})",
        f"Snapshot: {nombre}\nSnapshots antiguos eliminados: {borrados or 'ninguno'}",
    )
    return {"snapshot": nombre, "eliminados": borrados}
