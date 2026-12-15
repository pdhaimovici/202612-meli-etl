from datetime import datetime, timezone

from google.cloud import bigquery

from etl.config import cargar_yaml, validar
from etl.load import cargar_filas, serializar
from etl.simulated import DATA_SOURCE, generar_publicaciones, generar_vendedores
from etl.transform import (
    calcular_limites_atipicos,
    calcular_precio_usd,
    nuevo_job_run,
    transformar_publicacion,
)

COTIZACION_SIMULADA = 0.0007


def correr(cargar=True):
    config = cargar_yaml()
    validar(config)
    proyecto = config["proyecto"]["gcp_project_id"]
    dataset = config["proyecto"]["dataset"]
    tablas = config["tablas"]

    job_run = nuevo_job_run()
    inicio = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)

    vendedores = generar_vendedores()
    crudas = generar_publicaciones(vendedores)

    precios_usd = [
        calcular_precio_usd(
            c["precio_publicacion"], c["moneda_publicacion"], COTIZACION_SIMULADA
        )
        for c in crudas
    ]
    limites = calcular_limites_atipicos(precios_usd)

    publicaciones = [
        transformar_publicacion(c, COTIZACION_SIMULADA, job_run, DATA_SOURCE, limites)
        for c in crudas
    ]
    filas_vendedores = [
        {**v, "job_run": job_run, "data_source": DATA_SOURCE} for v in vendedores
    ]

    cargados = 0
    if cargar:
        cliente = bigquery.Client(project=proyecto)
        cargados = cargar_filas(
            cliente, proyecto, dataset, tablas["publicaciones"], serializar(publicaciones)
        )
        cargar_filas(
            cliente, proyecto, dataset, tablas["vendedores"], serializar(filas_vendedores)
        )
        fin = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
        control = [
            {
                "job_run": job_run,
                "inicio": inicio,
                "fin": fin,
                "duracion_segundos": int((fin - inicio).total_seconds()),
                "estado": "SUCCESS",
                "fuente": DATA_SOURCE,
                "extraidos": len(crudas),
                "descartados": 0,
                "cargados": cargados,
                "codigo_error": None,
            }
        ]
        for fila in control:
            fila["inicio"] = fila["inicio"].strftime("%Y-%m-%dT%H:%M:%S")
            fila["fin"] = fila["fin"].strftime("%Y-%m-%dT%H:%M:%S")
        cargar_filas(
            cliente, proyecto, dataset, tablas["control_corridas"], serializar(control)
        )

    return {"job_run": job_run, "extraidos": len(crudas), "cargados": cargados}


if __name__ == "__main__":
    print(correr(cargar=False))