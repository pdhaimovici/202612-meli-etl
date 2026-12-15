from google.cloud import bigquery


def cargar_filas(cliente, proyecto, dataset, tabla, filas):
    if not filas:
        return 0
    destino = f"{proyecto}.{dataset}.{tabla}"
    configuracion = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        create_disposition=bigquery.CreateDisposition.CREATE_NEVER,
    )
    trabajo = cliente.load_table_from_json(filas, destino, job_config=configuracion)
    trabajo.result()
    return len(filas)


def serializar(filas):
    resultado = []
    for fila in filas:
        copia = dict(fila)
        if copia.get("job_run") is not None:
            copia["job_run"] = copia["job_run"].strftime("%Y-%m-%dT%H:%M:%S")
        resultado.append(copia)
    return resultado