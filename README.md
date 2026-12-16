# Desafío Técnico: ETL de publicaciones Samsung Galaxy A17 en Mercado Libre
 
ETL en Python que extrae publicaciones nuevas del **Samsung Galaxy A17** (todas sus variantes) de Mercado Libre Argentina, las transforma y las carga en BigQuery para responder cinco preguntas de negocio con SQL.
 
> **Observaciones Relevantes.** La aplicación de Mercado Libre Developers no fue aprobada a tiempo para esta entrega, por lo que no se obtuvieron un Client ID y un Client Secret operativos. Como resultado, **no se realizaron pruebas de campo contra la API en producción** y la lógica de extracción se validó sobre datos simulados.
>
> - El diseño del ETL (endpoints, parámetros, campos, modelo de datos y DDL) sigue la **documentación oficial de la API**.
> - Los datos cargados y los resultados de este documento son **simulados**: los mismos se encuentran documentados (`fixtures/api`) y están rotulados como `SIMULATED` en la base. Su función es probar que el proceso y las consultas funcionan, no reflejan el mercado real.
> - Lo único comprobado contra la API real son las respuestas sin credenciales del 15/12/2026 (sección 2).
> - **Observación:** el modelo presentado podría requerir ajustes frente al uso de la API en producción en casos donde la documentación oficial de la API no refleje la estructura y comportamiento real de la API a la fecha de hoy. En ese caso la ejecución queda registrada como `FAILED` con su código de error, o el dato queda vacío, y algunos resultados podrían verse afectados.
 
## Contenido
 
1. [Objetivo y alcance](#1-objetivo-y-alcance)
2. [Arquitectura](#2-arquitectura)
3. [Instalación y ejecución](#3-instalación-y-ejecución)
4. [Modelo de datos](#4-modelo-de-datos)
5. [Resolución de las cinco preguntas](#5-resolución-de-las-cinco-preguntas)
6. [Decisiones y desafíos](#6-decisiones-y-desafíos)
7. [Visualización de resultados](#7-visualización-de-resultados)
 
---
 
## 1. Objetivo y alcance
 
**Objetivo.** Desarrollar una automatización del tipo ETL que acceda a las APIs públicas de Mercado Libre utilizando el lenguaje de programación Python.
 
**Alcance.** Best seller de Mercado Libre en Argentina requiere datos particulares referidos a publicaciones de "Samsung Galaxy XXX", pueden elegir el que quieran.
 
**Modelo elegido: Samsung Galaxy A17, todas sus variantes** Un best seller se explica mejor con un modelo masivo. El A17 se presenta como líder en ventas de celulares en Mercado Libre en 2026 según el siguiente [artículo](https://www.iprofesional.com/tecnologia/470226-3-celulares-mas-vendidos-en-mercado-libre-argentina-en-noviembre-2026). Solo se consideran publicaciones **nuevas**, entendidas como condición "nuevo" (no como carga incremental).
 
**Preguntas por responder** (sección 5):
 
1. ¿Hay algún vendedor con múltiples publicaciones? ¿Con cuántas?
2. ¿Promedio de ventas por seller?
3. ¿Precio promedio en dólares?
4. ¿Porcentaje de artículos con garantía?
5. ¿Métodos de shipping que ofrecen?
 
**Requisitos de la consigna que cumple el código**
 
- Endpoints: `/currencies`, `/currency_conversions`, `/search`, `/items`.
- Paginado de 50 registros, con tope opcional de registros (`extraccion.max_registros_por_corrida`).
- Campo `job_run` (fecha y hora) idéntico en todos los registros de una ejecución.
- Archivo de configuración y variables de entorno para credenciales.
 
**Estado por componente**
 
| Componente | Estado | Cómo se comprobó |
|---|---|---|
| Extracción: paginado de 50, tope, detalle por lotes de 20, filtros y deduplicación | Funciona con respuestas simuladas | Ejecución de contrato: 137 publicaciones leídas, 23 descartadas, 114 cargadas |
| Transformación (USD, garantía, logística, atípicos, precios inválidos) | Funciona | Pruebas automáticas y ejecuciones con respuestas simuladas |
| Cliente HTTP y manejo de errores (403, 429, timeout, JSON inválido) | Funciona | 31 pruebas automáticas en total, sin red, con respuestas simuladas |
| Carga a BigQuery y registro de ejecuciones | Funciona | Ejecución de contrato con 114 publicaciones |
| Consultas de las cinco preguntas | Funcionan | Sobre datos simulados |
| Notebook con las cinco preguntas | Hecho | `notebooks/exploracion.ipynb` |
| Ejecución contra la API real (token, cotización, búsqueda y detalle) | **No comprobada** | Sin credenciales aprobadas, el token, la cotización y la búsqueda responden 400, 401 y 403, traducidos a códigos propios (sección 6.3) |
| Tablero en Looker Studio | Hecho | [Looker](https://datastudio.google.com/u/0/reporting/1dc6da31-36c2-4691-aa87-7c29936eebb8/page/vBdFG) |
 
## 2. Arquitectura
 
```text
API de Mercado Libre                    Respuestas de prueba (fixtures/api)
  |-- /oauth/token                         (misma forma que la API;
  |-- /currencies                           datos simulados)
  |-- /currency_conversions/search               |
  |-- /sites/MLA/search                          |
  |-- /items/bulk                                |
  v                                              v
  FuenteHTTP  ------ mismas operaciones ------  FuenteArchivos
                         |
                         v
        extraction  ->  mapping  ->  transform  ->  load  ->  BigQuery (dataset meli)
                                                          |-- logs_executions
                                                          |-- listings
                                                          v
                                                     consultas SQL
```
 
La extracción es **una sola** para la API real y para las respuestas de prueba:
- recorre la búsqueda de a 50 registros
- valida las monedas con `/currencies`
- pide el detalle por lotes de 20 con `/items/bulk` (el multiget `/items?ids=` está en deprecación según la documentación oficial) y cuenta cada descarte por motivo. `transform` convierte precios
- clasifica garantía y logística y marca atípicos
- Los descartes y el estado de cada ejecución quedan en `logs_executions`.
 
**Módulos**
 
| Archivo | Responsabilidad |
|---|---|
| `etl/config.py` | Lee y valida `config/config.yaml`; carga las variables de entorno |
| `etl/http_client.py` | Llamadas HTTP con reintentos, con espera creciente y timeout |
| `etl/api.py` | Pedido de token, lectura de la cotización y búsqueda por página |
| `etl/sources.py` | Dos fuentes con las mismas operaciones: API real (`FuenteHTTP`) y archivos de prueba (`FuenteArchivos`) |
| `etl/extraction.py` | Extracción completa: paginado de 50, tope, detalle por lotes, filtros y descartes |
| `etl/mapping.py` | Convierte el detalle de una publicación a la fila de `listings` |
| `etl/simulated.py` | Generador simulado básico, rotulado `SIMULATED` |
| `etl/transform.py` | Moneda, garantía, logística, atípicos y deduplicación |
| `etl/load.py` | Carga a BigQuery |
| `etl/pipeline.py` | Orquestador: un comando corre el ETL y registra la ejecución |
| `sql/ddl.sql`, `sql/queries.sql` | Las dos tablas (DDL) y una consulta por pregunta, rotuladas P1 a P5 |
| `tools/generar_contratos.py` | Genera las respuestas de prueba en `fixtures/api` |
| `fixtures/api/` | Respuestas simuladas con la forma de la API y sus casos borde (`CASOS.md`) |
| `tests/` | Pruebas automáticas, sin red: extracción (`test_extraction.py`), llamadas HTTP y token (`test_http.py`) y transformación (`test_transform.py`) |
| `notebooks/` | Notebook con las cinco preguntas, cada una con su título (Pregunta 1 a 5) |
| `config/config.yaml` | Parámetros del proceso, sin secretos |
| `.env.example` | Plantilla de credenciales (`MELI_CLIENT_ID`, `MELI_CLIENT_SECRET`) sin valores; el `.env` real no se versiona |
 
**Fuentes y flujo entre módulos.** `pipeline.py` elige la fuente con `--fuente` y las tres terminan en el mismo proceso de transformación y carga:
 
- `simulada` (por defecto): `etl/simulated.py` genera 120 filas rotuladas `SIMULATED`. No pasa por la extracción.
- `contrato`: `FuenteArchivos` (`etl/sources.py`) lee las respuestas simuladas de `fixtures/api` y las procesa con el mismo `extraction.py` y `mapping.py` que la fuente real. Rotulada `SIMULATED`.
- `real`: `FuenteHTTP` (`etl/sources.py`) pide el token (`etl/api.py`) y llama a la API con los reintentos de `etl/http_client.py`. Rotulada `API`. No pudo ejecutarse por falta de credenciales aprobadas.
 
Después de la extracción, todas pasan por `transform.py` y `load.py` hasta las tablas `listings` y `logs_executions` de BigQuery. `config.py` aporta la configuración y los secretos a todo el flujo.
 
**Carpeta `fixtures/api`.** Respuestas de prueba con la forma documentada de la API (búsqueda, detalle, monedas y cotización) y valores inventados. Las genera `tools/generar_contratos.py` con semilla fija y `CASOS.md` describe los casos borde. La fuente `contrato` las lee en lugar de llamar a Mercado Libre.
 
**Autenticación.** El token se pide en cada ejecución con `client_credentials` (`etl/api.py`). No hay manejo de refresh token porque esa ruta no está implementada.
 
**Endpoints y acceso.** Verificado el 15/12/2026, sin credenciales aprobadas:
 
| Endpoint | Alcance | Respuesta |
|---|---|---|
| `/currencies/ARS` | Datos de la moneda (no es la cotización) | 200 |
| `/currency_conversions/search` | Cotización ARS a USD | 401 |
| `/sites/MLA/search` | Búsqueda paginada de a 50 | 403 |
| `/items/bulk` | Detalle de las publicaciones, hasta 20 por llamada | Sin verificar |
| `/oauth/token` | Autenticación de la aplicación | 400 con credenciales falsas |
 
Nota: Según la documentación oficial, mientras la aplicación está en revisión la emisión de tokens devuelve errores.
 
## 3. Instalación y ejecución
 
### 3.1 Requisitos
 
- Python 3 (probado con 3.13) y Git.
- Un proyecto de Google Cloud con BigQuery (alcanza el modo sandbox) y la CLI de Google Cloud (`gcloud` y `bq`).
- Para la fuente `real`: una aplicación aprobada en [Mercado Libre Developers](https://developers.mercadolibre.com.ar/devcenter?type=standard). Las fuentes `simulada` y `contrato` no la necesitan.
 
### 3.2 Instalar dependencias
 
```bash
git clone <URL-del-repositorio>
cd 202612-meli-etl
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
 
### 3.3 Configurar el proyecto
 
**Parámetros** en `config/config.yaml`:
 
| Clave | Alcance |
|---|---|
| `proyecto.gcp_project_id`, `proyecto.dataset` | Destino en BigQuery |
| `mercadolibre.site_id`, `busqueda`, `categoria` | Qué se busca |
| `mercadolibre.modelo_objetivo` | Modelo que se registra en cada ejecución |
| `mercadolibre.condicion_valor` | Condición aceptada (`new`) |
| `extraccion.tamano_pagina` | Registros por página; debe ser 50 (lo exige la consigna) |
| `api.base_url`, `api.timeout_segundos`, `api.endpoints` | Dirección y rutas de la API |
| `moneda.origen`, `moneda.destino` | Par de la cotización |
| `reintentos.*` | Cantidad y esperas de los reintentos |
| `tablas.*` | Nombres de las tablas |
 
También se leen `condicion_nueva_id`, `tamano_lote_detalle` (hasta 20) y `max_registros_por_corrida` (tope de publicaciones leídas). Todavía sin uso: `atipicos.factor_iqr` (la regla usa 1,5 fijo) y las rutas de catálogo.
 
**Credenciales.** Se cargan en un archivo `.env` en la raíz del repositorio, creado a partir de la plantilla `.env.example`:
 
```bash
cp .env.example .env
# editar .env y completar MELI_CLIENT_ID y MELI_CLIENT_SECRET
```
 
El `.env` no se versiona y los secretos no aparecen en logs ni mensajes de error. Solo la fuente `real` las necesita. Para Google Cloud, autenticarse con credenciales de aplicación (por ejemplo, `gcloud auth application-default login`).
 
### 3.4 Conectar con Google Cloud y crear las tablas
 
```bash
gcloud auth login
gcloud auth application-default login      # credenciales que usa el código
gcloud config set project <gcp_project_id>  # el mismo valor que en config.yaml
bq mk --dataset --location=US meli
bq query --use_legacy_sql=false < sql/ddl.sql
```
 
Crea el dataset `meli` y las tablas `logs_executions` y `listings` (sección 4). El orden importa: las tablas deben existir antes de ejecutar con `--cargar`.
 
### 3.5 Ejecutar el ETL
 
Se recomienda este orden: primero en seco, después cargando.
 
```bash
# 1. En seco con respuestas de prueba: extrae y transforma, pero no carga
python -m etl.pipeline --fuente contrato
 
# 2. Cargando a BigQuery
python -m etl.pipeline --fuente contrato --cargar
 
# Opcional: regenerar las respuestas de prueba (datos simulados, semilla fija)
python tools/generar_contratos.py
 
# Fuente real (requiere credenciales aprobadas en el .env)
python -m etl.pipeline --fuente real --cargar
```
 
| Fuente | Qué hace | Credenciales de Mercado Libre | Rótulo en la base |
|---|---|---|---|
| `simulada` (por defecto) | Generador básico de 120 filas; no pasa por la extracción | No | `SIMULATED` |
| `contrato` | Lee las respuestas de `fixtures/api` con la misma extracción que la API real | No | `SIMULATED` |
| `real` | Llama a la API de Mercado Libre | Sí | `API` |
 
Cada ejecución imprime `job_run`, extraídos, descartados (con el detalle por motivo), transformados y cargados. Con la fuente `contrato` se espera: 137 extraídos, 23 descartados y 114 cargados. Sin credenciales operativas, la fuente `real` se detiene antes de extraer; con `--cargar`, la ejecución queda registrada como `FAILED` con su código.
 
### 3.6 Consultar, probar y explorar
 
```bash
bq query --use_legacy_sql=false < sql/queries.sql   # las respuestas a las cinco preguntas
python -m pytest tests -q                           # pruebas automáticas (31)
```
 
Para el notebook: `pip install -r requirements-notebook.txt` y abrir `notebooks/exploracion.ipynb`.
 
## 4. Modelo de datos
 
Dos tablas. `logs_executions` es el control operativo (una fila por ejecución) y `listings` el detalle analítico (una fila por publicación y por ejecución). Se unen por `job_run`.
 
```sql
CREATE TABLE IF NOT EXISTS meli.logs_executions (
  job_run            DATETIME NOT NULL,
  inicio             DATETIME,           -- Timestamp de inicio de ejecución
  fin                DATETIME,           -- Timestamp de finalización de ejecución
  duracion_segundos  INT64,
  estado             STRING,             -- SUCCESS, PARTIAL, EMPTY o FAILED
  fuente             STRING,             -- Fuente de datos: API o SIMULATED
  modelo_objetivo    STRING,             -- Modelo target en la ejecución (x ej: Samsung Galaxy A17)
  extraidos          INT64,              -- Cantidad de registros obtenidos
  descartados        INT64,              -- Registros descartados (duplicados, sin id, no nuevos)
  cargados           INT64,              -- Cantidad de registros netos
  codigo_error       STRING              -- Código de error si falló; vacío si no
);
 
CREATE TABLE IF NOT EXISTS meli.listings (
  job_run               DATETIME NOT NULL,
  item_id               STRING NOT NULL,
  seller_id             INT64,
  titulo                STRING,             -- Título de publicación
  modelo                STRING,             -- Modelo
  category_id           STRING,             -- Categoría; sirve para detectar accesorios
  condicion             STRING,             -- Nuevo, usado, reacondicionado o caja abierta; solo entran nuevos
  moneda_publicacion    STRING,             -- Moneda en la que el vendedor fijó el precio
  precio_publicacion    NUMERIC,            -- Precio vigente en esa moneda; vacío si es cero o negativo
  tipo_cambio_ars_usd   NUMERIC,            -- Cotización usada en la ejecución para convertir
  precio_ars            NUMERIC,            -- Precio normalizado a pesos
  precio_usd            NUMERIC,            -- Precio normalizado a dólares; base de la pregunta 3
  es_atipico            BOOL,               -- Verdadero si el precio USD es un valor extremo; se marca, no se borra
  garantia_estado       STRING,             -- si, no o desconocido
  garantia_cruda        STRING,             -- Texto original de la garantía, sin interpretar
  envio_modo            STRING,             -- Modo de envío informado por la API (me2, me1, custom o not_specified)
  envio_logistica       STRING,             -- Full, Colecta, Flex, Places, Drop off u Otro
  envio_gratis          BOOL,               -- Verdadero si el envío es gratis para el comprador
  ventas_declaradas     INT64,              -- Cantidad vendida si la API la informa exacta; vacío si no
  ventas_crudas         STRING,             -- Valor original de ventas, sin convertir
  data_source           STRING NOT NULL     -- API o SIMULATED; evita mezclar datos reales con simulados
);
```
 
**Convenciones**
 
- `job_run` y todas las marcas de tiempo están en **UTC**. `DATETIME` no guarda la zona, por eso se declara aquí.
- Un dato que la fuente no informa queda **vacío**; nunca se inventa ni se reemplaza por 0.
- Los precios usan `NUMERIC` para evitar errores de coma flotante.
- `data_source` y `fuente` identifican si cada fila y cada ejecución son simuladas o de la API.
 
## 5. Resolución de las cinco preguntas
 
> Todos los resultados son **simulados**: salen de una ejecución de las respuestas de prueba (137 publicaciones leídas, 23 descartadas, 114 cargadas). Cada consulta lee la **última ejecución exitosa de la API** y, si no existe ninguna, la última simulada: una simulación posterior nunca pisa una ejecución real. El archivo completo es `sql/queries.sql`; abajo se muestra solo el cuerpo de cada una (en el archivo cada consulta antepone la CTE `ultima`, que resuelve esa regla).
 
```sql
WITH ultima AS (
  SELECT MAX(job_run) AS job_run
  FROM meli.logs_executions
  WHERE estado = 'SUCCESS'
    AND fuente = (SELECT IF(COUNTIF(fuente = 'API') > 0, 'API', 'SIMULATED')
                  FROM meli.logs_executions WHERE estado = 'SUCCESS')
)
```
 
### 5.1 ¿Hay algún vendedor con múltiples publicaciones? ¿Con cuántas?
 
```sql
SELECT seller_id, COUNT(*) AS publicaciones
FROM meli.listings
WHERE job_run = (SELECT job_run FROM ultima)
  AND seller_id IS NOT NULL
GROUP BY seller_id
HAVING COUNT(*) > 1
ORDER BY publicaciones DESC, seller_id;
```
 
**Resultado (simulado):** 26 vendedores tienen más de una publicación, desde 10 (vendedor 1005) hasta 2. Suman 111 de las 114 publicaciones cargadas: 1 vendedor tiene una sola y 2 publicaciones no informan vendedor, que se excluyen.
 
### 5.2 ¿Promedio de ventas por seller?
 
La consigna admite dos lecturas; se calculan las dos.
 
**Lectura principal:** suma de ventas declaradas por vendedor, promediada entre vendedores.
 
```sql
WITH ventas_por_vendedor AS (
  SELECT seller_id, SUM(ventas_declaradas) AS ventas
  FROM meli.listings
  WHERE job_run = (SELECT job_run FROM ultima)
    AND ventas_declaradas IS NOT NULL
    AND seller_id IS NOT NULL
  GROUP BY seller_id
)
SELECT ROUND(AVG(ventas), 2) AS promedio_ventas_por_vendedor, COUNT(*) AS vendedores_con_dato
FROM ventas_por_vendedor;
```
 
**Resultado (simulado):** 617,54 ventas por vendedor, sobre 26 vendedores con dato.
 
**Lectura alternativa:** promedio por publicación dentro de cada vendedor.
 
```sql
SELECT seller_id,
       COUNT(ventas_declaradas) AS publicaciones_con_dato,
       ROUND(AVG(ventas_declaradas), 2) AS promedio_por_publicacion
FROM meli.listings
WHERE job_run = (SELECT job_run FROM ultima)
  AND seller_id IS NOT NULL
GROUP BY seller_id
HAVING COUNT(ventas_declaradas) > 0
ORDER BY promedio_por_publicacion DESC;
```
 
**Resultado (simulado):** los promedios van de 38,0 (vendedores 1016 y 1022) a 279,0 (vendedor 1001).
 
**Limitaciones**
 
- Las ventas se toman por publicación. No se usan las transacciones totales del vendedor: incluyen otros productos y accesorios, y no miden las ventas del modelo.
- La suma solo cuenta publicaciones que informan ventas; un vendedor con pocas publicaciones informadas queda subestimado. Por eso se informa `vendedores_con_dato`.
- **Observacion:** la documentación oficial indica que `sold_quantity` no aparece sin el token del dueño de la publicación. Si con la API real no viene, la respuesta es "no disponible" y el resultado simulado de arriba solo prueba la mecánica. Un dato faltante nunca se reemplaza por 0.
 
### 5.3 ¿Precio promedio en dólares?
 
```sql
SELECT ROUND(AVG(IF(NOT es_atipico, precio_usd, NULL)), 2) AS promedio_sin_atipicos,
       ROUND(AVG(precio_usd), 2) AS promedio_crudo,
       COUNTIF(es_atipico) AS atipicos
FROM meli.listings
WHERE job_run = (SELECT job_run FROM ultima)
  AND precio_usd IS NOT NULL;
```
 
**Resultado (simulado):** USD 288,48 sin atípicos y USD 300,75 con ellos; 2 atípicos detectados.
 
- Los atípicos se marcan (regla de 1,5 veces el rango intercuartílico) y no se eliminan; se informan ambos promedios.
- Los precios en cero o negativos se guardan vacíos y no entran en el promedio.
- El universo mezcla variantes del A17 de distinto precio; es una limitación declarada.
 
### 5.4 ¿Porcentaje de artículos con garantía?
 
```sql
SELECT ROUND(100 * COUNTIF(garantia_estado = 'si') / COUNT(*), 2) AS pct_con_garantia_sobre_total,
       ROUND(100 * COUNTIF(garantia_estado = 'si') / NULLIF(COUNTIF(garantia_estado != 'desconocido'), 0), 2) AS pct_sobre_las_que_informan,
       COUNTIF(garantia_estado = 'desconocido') AS desconocidas
FROM meli.listings
WHERE job_run = (SELECT job_run FROM ultima);
```
 
**Resultado (simulado):** 38,6 % sobre el total; 52,38 % sobre las que informan; 30 desconocidas.
 
La garantía tiene tres estados y la ausencia de información no se interpreta como "sin garantía". La clasificación ignora mayúsculas y tildes y reconoce negaciones ("Sin garantía", "No tiene garantía"). Se publican los dos denominadores porque la respuesta depende de cuántas publicaciones informan el dato.
 
### 5.5 ¿Métodos de shipping que ofrecen?
 
```sql
SELECT COALESCE(envio_logistica, 'Sin dato') AS envio_logistica,
       COUNT(*) AS publicaciones,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct,
       ROUND(100 * COUNTIF(envio_gratis) / COUNT(*), 2) AS pct_envio_gratis
FROM meli.listings
WHERE job_run = (SELECT job_run FROM ultima)
GROUP BY 1
ORDER BY publicaciones DESC;
```
 
**Resultado (simulado):**
 
| envio_logistica | publicaciones | pct | pct_envio_gratis |
|---|---|---|---|
| Colecta | 33 | 28,95 | 48,48 |
| Flex | 18 | 15,79 | 50,0 |
| Drop off | 17 | 14,91 | 52,94 |
| Places | 17 | 14,91 | 41,18 |
| Full | 15 | 13,16 | 33,33 |
| Otro | 11 | 9,65 | 45,45 |
| Sin dato | 3 | 2,63 | 0,0 |
 
Los métodos se responden con la **logística**. `envio_modo` (me2, me1, custom, not_specified) se guarda en la tabla pero no se tabula aquí. "Otro" agrupa las publicaciones con logística no especificada y "Sin dato" las que no traen bloque de envío. La equivalencia entre los códigos técnicos de la API y los nombres comerciales debe validarse con respuestas reales.
 
## 6. Decisiones y desafíos
 
### 6.1 Decisiones de diseño
 
- **Dos tablas como DDL.** Una tabla de control operativo y otra de análisis.
- **Una foto por ejecución.** No se actualizan filas: cada ejecución agrega las suyas con el mismo `job_run`. BigQuery sandbox no admite DML y el histórico queda disponible.
- **Solo datos validados.** Ventas, categoría, modelo y logística quedan vacíos cuando la fuente no los informa; el valor original se conserva junto al interpretado.
- **Precios normalizados** en pesos y en dólares para toda publicación, así se promedia sobre una sola columna y se permite evaluar las operaciones en constant currency.
- **Cotización:** la última disponible a la fecha del `job_run`. No se guarda una fecha de cotización aparte.
- **Casos Atípicos** quedan marcados, no se eliminan datos / registros consultados.
- **Fuente Prioritaria** en cada fila y cada ejecución, y consultas que priorizan la ejecución real sobre la simulada.
- **Criterio de extracción** `FuenteHTTP` y `FuenteArchivos` ofrecen las mismas operaciones; cuando haya credenciales, cambia la fuente y no la lógica.
- **Catálogo no implementado.** La documentación oficial menciona al catálogo (`/products/search`) como otra forma de llegar a las publicaciones. La mapeamos como oportunidad de mejora: se encuentra fuera de los 4 endpoints solicitados. Queda contemplado en `config.yaml` sin uso.
- **Eficiencia** El detalle se pide por lotes de hasta 20 publicaciones en vez de una llamada por publicación, la extracción respeta un tope de registros por ejecución y cada ejecución hace una sola carga a BigQuery.
 
### 6.2 Calidad de datos y trazabilidad
 
- **Descartes contados por motivo** y sumados en `logs_executions.descartados`: sin identificador, duplicadas, no nuevas (en la búsqueda o en el detalle), error en el detalle y otra categoría. En la última ejecución de contrato: 6 duplicadas, 6 no nuevas en la búsqueda, 3 con error en el detalle, 3 no nuevas en el detalle y 5 de otra categoría (accesorios), de 137 leídas.
- **Condición revalidada** sobre el detalle de cada publicación: reacondicionado y caja abierta no son nuevos.
- **Precios en cero o negativos** pasan a vacío. **Ventas faltantes** quedan vacías, nunca en 0.
- **Garantía** normalizada en tres estados, con prueba automática para cada caso.
 
### 6.3 Manejo de errores
 
- **Reintentos** (`etl/http_client.py`): ante 429, errores 5xx, timeouts y cortes de conexión, con espera creciente y respetando `Retry-After`. 403 y 404 no se reintentan. Un error en un lote de detalle no corta la ejecución: esa publicación se descarta y se cuenta.
- **Estados de ejecución:** `SUCCESS`, `EMPTY` (sin publicaciones elegibles) y `FAILED` (con código). `PARTIAL` está contemplado y no implementado.
- **Códigos de error:** el registro guarda solo el código, nunca el texto del error ni valores de configuración.
 
| Código | Significado |
|---|---|
| `CFG-101`, `CFG-102`, `CFG-103` | Configuración inválida: `tamano_pagina` distinto de 50, sección faltante o variable de entorno ausente |
| `AUT-101` a `AUT-104` | Token: error HTTP, timeout, respuesta sin token o JSON inválido |
| `EXT-101`, `EXT-102` | Cotización: error HTTP, ausente o inválida |
| `EXT-201` | Búsqueda con error HTTP |
| `EXT-301`, `EXT-302` | Detalle: error HTTP o formato inesperado |
| `EXT-401`, `EXT-402` | `/currencies`: error HTTP o moneda no reconocida |
| `EXT-501` | Falta un archivo de respuestas de prueba |
| `EXT-503`, `EXT-601` | Timeout o corte agotados los reintentos; respuesta no JSON o con formato inesperado |
| `ETL-900` | Error no previsto |
 
### 6.4 Limitaciones y premisas
 
Las que hay que conocer para leer los resultados. El detalle de cada premisa y su nivel de evidencia está en [`docs/premisas.md`](docs/premisas.md).
 
1. **No hay datos reales ni pruebas de campo.** Lo cargado y las respuestas de la sección 5 son simulados.
2. **Autenticación, cotización y búsqueda sin verificar.** El token usa `client_credentials`; el formato de la cotización (`x-format-new: true`) y la forma de la búsqueda se basan en la documentación oficial.
3. **Ventas por publicación.** Según la documentación oficial, `sold_quantity` no aparece sin el token del dueño. Con la API real puede no venir y la respuesta sería "no disponible".
4. **Posibles restricciones de acceso.** Con credenciales reales, la búsqueda o el detalle podrían responder con errores de acceso; la ejecución quedaría como `FAILED` con su código y no se cargarían datos.
5. **Sin nombre del vendedor.** Se guarda `seller_id`, no el `nickname`, que está en `/users` (fuera de los cuatro endpoints definidos).
 
### 6.5 Mejoras posibles
 
- Validar la extracción con credenciales aprobadas y ajustar el mapeo a las respuestas reales.
- Incorporar `/users/bulk` para obtener el `nickname` de cada vendedor.
- Implementar el catálogo de productos como alternativa de búsqueda.
- Registrar los errores de configuración, guardar los códigos HTTP por endpoint e implementar `PARTIAL`.
 
## 7. Visualización de resultados
 
- **Notebook** (`notebooks/exploracion.ipynb`): muestra las cinco respuestas leyendo de BigQuery.
- **Looker Studio:** [tablero](https://datastudio.google.com/u/0/reporting/1dc6da31-36c2-4691-aa87-7c29936eebb8/page/vBdFG) conectado a BigQuery. Los datos que muestra son simulados.
 
