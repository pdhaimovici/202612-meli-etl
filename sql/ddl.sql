CREATE TABLE IF NOT EXISTS meli.publicaciones (
  job_run DATETIME NOT NULL,
  item_id STRING NOT NULL,
  seller_id INT64,
  titulo STRING,
  moneda_publicacion STRING,
  precio_publicacion NUMERIC,
  tipo_cambio_ars_usd NUMERIC,
  precio_ars NUMERIC,
  precio_usd NUMERIC,
  es_atipico BOOL,
  condicion STRING,
  garantia_estado STRING,
  garantia_cruda STRING,
  envio_modo STRING,
  envio_logistica STRING,
  envio_gratis BOOL,
  ventas_declaradas INT64,
  data_source STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS meli.vendedores (
  job_run DATETIME NOT NULL,
  seller_id INT64 NOT NULL,
  apodo STRING,
  nivel_reputacion STRING,
  transacciones_total INT64,
  data_source STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS meli.control_corridas (
  job_run DATETIME NOT NULL,
  inicio DATETIME,
  fin DATETIME,
  duracion_segundos INT64,
  estado STRING,
  fuente STRING,
  extraidos INT64,
  descartados INT64,
  cargados INT64,
  codigo_error STRING
);