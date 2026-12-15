import sys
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
CODIGO_ERROR_GENERICO = "ETL-900"
FORMATO_FECHA = "%Y-%m-%dT%H:%M:%S"


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def registrar_corrida(cliente, proyecto, dataset, tabla, job_run, inicio,
                      estado, modelo_objetivo, extraidos, cargados,
                      codigo_error=None):
    fin = _ahora()
    fila = {
        "job_run": job_run,
        "inicio": inicio.strftime(FORMATO_FECHA),
        "fin": fin.strftime(FORMATO_FECHA),
        "duracion_segundos": int((fin - inicio).total_seconds()),
        "estado": estado,
        "fuente": DATA_SOURCE,
        "modelo_objetivo": modelo_objetivo,
        "extraidos": extraidos,
        "descartados": 0,
        "cargados": cargados,
        "codigo_error": codigo_error,
    }
    cargar_filas(cliente, proyecto, dataset, tabla, serializar([fila]))


def correr(cargar=True):
    config = cargar_yaml()
    validar(config)
    proyecto = config["proyecto"]["gcp_project_id"]
    dataset = config["proyecto"]["dataset"]
    tablas = config["tablas"]
    modelo_objetivo = config["mercadolibre"]["modelo_objetivo"]

    job_run = nuevo_job_run()
    inicio = _ahora()
    cliente = None
    extraidos = 0
    cargados = 0

    try:
        vendedores = generar_vendedores()
        crudas = generar_publicaciones(vendedores)
        extraidos = len(crudas)

        precios_usd = [
            calcular_precio_usd(
                c["precio_publicacion"], c["moneda_publicacion"], COTIZACION_SIMULADA
            )
            for c in crudas
        ]
        limites = calcular_limites_atipicos(precios_usd)

        listings = [
            transformar_publicacion(c, COTIZACION_SIMULADA, job_run, DATA_SOURCE, limites)
            for c in crudas
        ]

        if cargar:
            cliente = bigquery.Client(project=proyecto)
            cargados = cargar_filas(
                cliente, proyecto, dataset, tablas["listings"], serializar(listings)
            )
            estado = "EMPTY" if extraidos == 0 else "SUCCESS"
            registrar_corrida(
                cliente, proyecto, dataset, tablas["logs_executions"],
                job_run, inicio, estado, modelo_objetivo, extraidos, cargados,
            )
    except Exception as error:
        if cargar and cliente is not None:
            try:
                registrar_corrida(
                    cliente, proyecto, dataset, tablas["logs_executions"],
                    job_run, inicio, "FAILED", modelo_objetivo, extraidos, cargados,
                    codigo_error=getattr(error, "codigo", CODIGO_ERROR_GENERICO),
                )
            except Exception:
                print("No se pudo registrar la corrida fallida", file=sys.stderr)
        raise

    return {"job_run": job_run, "extraidos": extraidos, "cargados": cargados}


if __name__ == "__main__":
    print(correr(cargar=False))