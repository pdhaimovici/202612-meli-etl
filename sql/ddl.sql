CREATE TABLE IF NOT EXISTS meli.logs_executions (
  job_run            DATETIME NOT NULL,
  inicio             DATETIME,           -- Timestamp de inicio de ejecución
  fin                DATETIME,           -- Timestamp de finalización de ejecución
  duracion_segundos  INT64,
  estado             STRING,             -- SUCCESS, PARTIAL, EMPTY o FAILED
  fuente             STRING,             -- Fuente de datos: API o simulados
  modelo_objetivo    STRING,             -- Modelo target en la ejecuciÃ³n (x ej: Samsung Galaxy A17)
  extraidos          INT64,              -- Cantidad de registros obtenidos
  descartados        INT64,              -- Cantidad de registros descartados por filtros
  cargados           INT64,              -- Cantidad de registros netos
  codigo_error       STRING              -- Default vacío, indica código de error si falló
);

CREATE TABLE IF NOT EXISTS meli.listings (
  job_run               DATETIME NOT NULL,
  item_id               STRING NOT NULL,
  seller_id             INT64,
  titulo                STRING,             -- Título de publicación
  modelo                STRING,             -- Modelo
  category_id           STRING,             -- Categoría de la publicación; sirve para detectar accesorios
  condicion             STRING,             -- Nuevo, usado, reacondicionado o caja abierta; solo entran nuevos
  moneda_publicacion    STRING,             -- Moneda en la que el vendedor fijó el precio
  precio_publicacion    NUMERIC,            -- Precio vigente en esa moneda, con descuento incluido
  tipo_cambio_ars_usd   NUMERIC,            -- Cotización usada en la ejecuciÃ³n para convertir
  precio_ars            NUMERIC,            -- Precio normalizado a pesos, sin importar la moneda original
  precio_usd            NUMERIC,            -- Precio normalizado a dólares; base de la pregunta 3
  es_atipico            BOOL,               -- Verdadero si el precio USD es un valor extremo; se marca, no se borra
  garantia_estado       STRING,             -- Clasificación: si, no o desconocido
  garantia_cruda        STRING,             -- Texto original de la garantía, sin interpretar
  envio_modo            STRING,             -- Modo de envío informado por la API; respaldo de la logística
  envio_logistica       STRING,             -- Tipo de logística con nombre comercial: Full, Colecta, Flex, etc.
  envio_gratis          BOOL,               -- Verdadero si el envío es gratis para el comprador
  ventas_declaradas     INT64,              -- Cantidad vendida si la API la informa exacta; vacío si no
  ventas_crudas         STRING,             -- Valor original de ventas, por ejemplo un rango, sin convertir
  data_source           STRING NOT NULL     -- API o SIMULATED; evita mezclar datos reales con simulados
);