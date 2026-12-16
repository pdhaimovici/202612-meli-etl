import argparse
import sys
from datetime import datetime, timezone

from google.cloud import bigquery

from etl.config import cargar_secretos, cargar_yaml, validar
from etl.extract import obtener_token
from etl.extraer import extraer
from etl.fuentes import FuenteArchivos, FuenteHTTP
from etl.load import cargar_filas, serializar
from etl.simulated import DATA_SOURCE, generar_publicaciones, generar_vendedores
from etl.transform import (
    calcular_limites_atipicos,
    calcular_precio_usd,
    deduplicar,
    nuevo_job_run,
    transformar_publicacion,
)

COTIZACION_SIMULADA = 0.0007
CODIGO_ERROR_GENERICO = "ETL-900"
FORMATO_FECHA = "%Y-%m-%dT%H:%M:%S"
FUENTES = {"simulada": DATA_SOURCE, "contrato": DATA_SOURCE, "real": "API"}


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def registrar_corrida(cliente, proyecto, dataset, tabla, job_run, inicio, estado,
                      modelo_objetivo, extraidos, descartados, cargados,
                      codigo_error=None, fuente=DATA_SOURCE):
    fin = _ahora()
    fila = {
        "job_run": job_run,
        "inicio": inicio.strftime(FORMATO_FECHA),
        "fin": fin.strftime(FORMATO_FECHA),
        "duracion_segundos": int((fin - inicio).total_seconds()),
        "estado": estado,
        "fuente": fuente,
        "modelo_objetivo": modelo_objetivo,
        "extraidos": extraidos,
        "descartados": descartados,
        "cargados": cargados,
        "codigo_error": codigo_error,
    }
    cargar_filas(cliente, proyecto, dataset, tabla, serializar([fila]))


def _extraer_simulado(config):
    crudas = generar_publicaciones(generar_vendedores())
    return crudas, COTIZACION_SIMULADA, len(crudas), {}


def _extraer_contrato(config):
    return extraer(config, FuenteArchivos())


def _extraer_real(config):
    secretos = cargar_secretos()
    token = obtener_token(
        config, secretos["MELI_CLIENT_ID"], secretos["MELI_CLIENT_SECRET"]
    )
    return extraer(config, FuenteHTTP(config, token))


EXTRACTORES = {
    "simulada": _extraer_simulado,
    "contrato": _extraer_contrato,
    "real": _extraer_real,
}


def filtrar_nuevas(crudas, condicion_valor):
    nuevas = [c for c in crudas if c.get("condicion") == condicion_valor]
    return nuevas, len(crudas) - len(nuevas)


def correr(cargar=True, fuente="simulada"):
    if fuente not in FUENTES:
        raise ValueError(f"Fuente desconocida: {fuente}")
    rotulo_fuente = FUENTES[fuente]

    config = cargar_yaml()
    validar(config)
    proyecto = config["proyecto"]["gcp_project_id"]
    dataset = config["proyecto"]["dataset"]
    tablas = config["tablas"]
    modelo_objetivo = config["mercadolibre"]["modelo_objetivo"]
    condicion_valor = config["mercadolibre"].get("condicion_valor", "new")

    job_run = nuevo_job_run()
    inicio = _ahora()
    cliente = bigquery.Client(project=proyecto) if cargar else None
    extraidos = 0
    descartados = 0
    cargados = 0
    transformados = 0
    descartes = {}

    try:
        crudas, cotizacion, extraidos, descartes = EXTRACTORES[fuente](config)

        crudas, duplicadas = deduplicar(crudas)
        crudas, no_nuevas = filtrar_nuevas(crudas, condicion_valor)
        descartes["duplicadas"] = descartes.get("duplicadas", 0) + duplicadas
        descartes["no_nuevas_detalle"] = descartes.get("no_nuevas_detalle", 0) + no_nuevas
        descartados = sum(descartes.values())

        precios_usd = [
            calcular_precio_usd(
                c.get("precio_publicacion"), c.get("moneda_publicacion"), cotizacion
            )
            for c in crudas
        ]
        limites = calcular_limites_atipicos(precios_usd)

        listings = [
            transformar_publicacion(c, cotizacion, job_run, rotulo_fuente, limites)
            for c in crudas
        ]
        transformados = len(listings)

        if cargar:
            cargados = cargar_filas(
                cliente, proyecto, dataset, tablas["listings"], serializar(listings)
            )
            estado = "EMPTY" if not listings else "SUCCESS"
            registrar_corrida(
                cliente, proyecto, dataset, tablas["logs_executions"],
                job_run, inicio, estado, modelo_objetivo,
                extraidos, descartados, cargados, fuente=rotulo_fuente,
            )
    except Exception as error:
        if cargar and cliente is not None:
            try:
                registrar_corrida(
                    cliente, proyecto, dataset, tablas["logs_executions"],
                    job_run, inicio, "FAILED", modelo_objetivo,
                    extraidos, descartados, cargados,
                    codigo_error=getattr(error, "codigo", CODIGO_ERROR_GENERICO),
                    fuente=rotulo_fuente,
                )
            except Exception:
                print("No se pudo registrar la corrida fallida", file=sys.stderr)
        raise

    return {
        "job_run": job_run,
        "extraidos": extraidos,
        "descartados": descartados,
        "transformados": transformados,
        "cargados": cargados,
        "descartes": descartes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fuente", choices=sorted(FUENTES), default="simulada")
    parser.add_argument("--cargar", action="store_true")
    args = parser.parse_args()
    print(correr(cargar=args.cargar, fuente=args.fuente))