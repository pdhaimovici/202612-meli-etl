CREATE TABLE IF NOT EXISTS meli.cotizaciones (
  job_run         DATETIME NOT NULL,
  moneda_origen   STRING   NOT NULL,
  moneda_destino  STRING   NOT NULL,
  tipo_cambio     NUMERIC  NOT NULL,
  fecha_cotizacion DATETIME
);

CREATE TABLE IF NOT EXISTS meli.publicaciones (
  job_run            DATETIME NOT NULL,
  item_id            STRING   NOT NULL,
  seller_id          INT64,
  titulo             STRING,
  moneda_original    STRING,
  precio_original    NUMERIC,
  precio_usd         NUMERIC,
  condicion          STRING,
  garantia_estado    STRING,
  garantia_cruda     STRING,
  envio_modo         STRING,
  envio_logistica    STRING,
  envio_gratis       BOOL,
  ventas_declaradas  INT64,
  data_source        STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS meli.vendedores (
  job_run             DATETIME NOT NULL,
  seller_id           INT64    NOT NULL,
  apodo               STRING,
  nivel_reputacion    STRING,
  transacciones_total INT64,
  data_source         STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS meli.control_corridas (
  job_run            DATETIME NOT NULL,
  inicio             DATETIME,
  fin                DATETIME,
  estado             STRING,
  fuente             STRING,
  extraidos          INT64,
  descartados        INT64,
  cargados           INT64,
  codigo_error       STRING
);

