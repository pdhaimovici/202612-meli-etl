# Desafío Técnico: ETL de publicaciones Samsung Galaxy A17 en Mercado Libre
 
ETL en Python que extrae publicaciones nuevas del **Samsung Galaxy A17** (todas sus variantes) de Mercado Libre Argentina, las transforma y las carga en BigQuery para responder cinco preguntas de negocio con SQL.
 
> **Alcance y descargo.** La aplicación de Mercado Libre Developers no fue aprobada a tiempo para esta entrega, por lo que no se obtuvieron un Client ID y un Client Secret operativos ni un token. En consecuencia, **no se realizaron pruebas de campo contra la API en producción** y la lógica de extracción no pudo validarse con respuestas reales.
>
> - El diseño del ETL (endpoints, parámetros, campos, modelo de datos y DDL) sigue la **documentación oficial de la API**.
> - Todos los datos cargados y todos los resultados de este documento son **simulados**: provienen de respuestas sintéticas que imitan la forma documentada (`fixtures/api`) y están rotulados `SIMULATED` en la base. Prueban que el proceso y las consultas funcionan; no describen el mercado real.
> - Lo único comprobado contra la API real son las respuestas sin credenciales del 15/12/2026 (sección 2).
> - **Inferencia:** con credenciales reales, algunos accesos o campos podrían comportarse distinto de lo supuesto (restricciones de acceso en la búsqueda o en el detalle, campos que solo ve el dueño de la publicación, o un formato de respuesta diferente). En ese caso la corrida queda registrada como `FAILED` con su código de error, o el dato queda vacío, y algunos resultados podrían verse afectados.
 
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
 
**Objetivo.** Automatizar un proceso ETL que acceda a las APIs públicas de Mercado Libre con Python, para entregar datos de las publicaciones de "Samsung Galaxy XXX" a un best seller de la plataforma en Argentina.
 
**Modelo elegido: Samsung Galaxy A17, todas sus variantes** (4G, 5G y otras). Un best seller se explica mejor con un modelo masivo que con uno premium. La evidencia es indirecta: prensa y listados de la plataforma muestran al A17 como continuador del A16, que lideró las ventas de celulares en Mercado Libre en 2026. No existe un ranking oficial por modelo. Solo se consideran publicaciones **nuevas**, entendidas como condición "nuevo" (no como carga incremental).
 
**Preguntas por responder** (sección 5):
 
1. ¿Hay algún vendedor con múltiples publicaciones? ¿Con cuántas?
2. ¿Promedio de ventas por seller?
3. ¿Precio promedio en dólares?
4. ¿Porcentaje de artículos con garantía?
5. ¿Métodos de shipping que ofrecen?
 
**Requisitos de la consigna que cumple el código**
 
- Endpoints: `/currencies`, `/currency_conversions`, `/search`, `/items`.
- Paginado de 50 registros, con tope opcional de registros (`extraccion.max_registros_por_corrida`).
- Campo `job_run` (fecha y hora) idéntico en todos los registros de una corrida.
- Archivo de configuración y variables de entorno para credenciales.
 
**Estado por componente**
 
| Componente | Estado | Cómo se comprobó |
|---|---|---|
| Extracción: paginado de 50, tope, detalle por lotes de 20, filtros y deduplicación | Funciona con respuestas sintéticas | Corrida de contrato: 137 publicaciones leídas, 23 descartadas, 114 cargadas |
| Transformación (USD, garantía, logística, atípicos, precios inválidos) | Funciona | Pruebas automáticas y corridas con respuestas sintéticas |
| Cliente HTTP y manejo de errores (403, 429, timeout, JSON inválido) | Funciona | 31 pruebas automáticas en total, sin red, con respuestas simuladas |
| Carga a BigQuery y registro de corridas | Funciona | Corrida de contrato con 114 publicaciones |
| Consultas de las cinco preguntas | Funcionan | Sobre datos simulados |
| Notebook con las cinco preguntas | Hecho | `notebooks/exploracion.ipynb` |
| Ejecución contra la API real (token, cotización, búsqueda y detalle) | **No comprobada** | Sin credenciales aprobadas, el token, la cotización y la búsqueda responden 400, 401 y 403, traducidos a códigos propios (sección 6.3) |
| Tablero en Looker Studio | Pendiente (opcional) | |
 
## 2. Arquitectura
 
```text
API de Mercado Libre                    Respuestas de prueba (fixtures/api)
  |-- /oauth/token                         (misma forma que la API;
  |-- /currencies                           datos sintéticos)
  |-- /currency_conversions/search               |
  |-- /sites/MLA/search                          |
  |-- /items/bulk                                |
  v                                              v
  FuenteHTTP  ------ mismas operaciones ------  FuenteArchivos
                         |
                         v
        extraer  ->  mapeo  ->  transform  ->  load  ->  BigQuery (dataset meli)
                                                          |-- logs_executions
                                                          |-- listings
                                                          v
                                                     consultas SQL
```
 
La extracción es **una sola** para la API real y para las respuestas de prueba: recorre la búsqueda de a 50 (con tope de registros), valida las monedas con `/currencies`, pide el detalle por lotes de 20 con `/items/bulk` (el multiget `/items?ids=` está en deprecación según la documentación oficial) y cuenta cada descarte por motivo. `transform` convierte precios, clasifica garantía y logística y marca atípicos. Los descartes y el estado de cada corrida quedan en `logs_executions`.
 
**Módulos**
 
| Archivo | Responsabilidad |
|---|---|
| `etl/config.py` | Lee y valida `config/config.yaml`; carga los secretos desde variables de entorno |
| `etl/http_client.py` | Llamadas HTTP con reintentos, espera creciente y timeout |
| `etl/extract.py` | Pedido de token, lectura de la cotización y búsqueda por página |
| `etl/fuentes.py` | Dos fuentes con las mismas operaciones: API real (`FuenteHTTP`) y archivos de prueba (`FuenteArchivos`) |
| `etl/extraer.py` | Extracción completa: paginado de 50, tope, detalle por lotes, filtros y descartes |
| `etl/mapeo.py` | Convierte el detalle de una publicación a la fila de `listings` |
| `etl/simulated.py` | Generador simulado básico, rotulado `SIMULATED` |
| `etl/transform.py` | Moneda, garantía, logística, atípicos y deduplicación |
| `etl/load.py` | Carga a BigQuery |
| `etl/pipeline.py` | Orquestador: un comando corre el ETL y registra la corrida |
| `sql/ddl.sql`, `sql/queries.sql` | Las dos tablas y una consulta por pregunta |
| `tools/generar_contratos.py` | Genera las respuestas de prueba en `fixtures/api` |
| `fixtures/api/` | Respuestas sintéticas con la forma de la API y sus casos borde (`CASOS.md`) |
| `tests/` | Pruebas automáticas de la transformación |
| `notebooks/` | Notebook con las cinco preguntas |
 
**Endpoints y acceso.** Verificado el 15/12/2026, sin credenciales aprobadas:
 
| Endpoint | Para qué | Respuesta |
|---|---|---|
| `/currencies/ARS` | Datos de la moneda (no es la cotización) | 200 |
| `/currency_conversions/search` | Cotización ARS a USD | 401 |
| `/sites/MLA/search` | Búsqueda paginada de a 50 | 403 |
| `/items/bulk` | Detalle de las publicaciones, hasta 20 por llamada | Sin verificar |
| `/oauth/token` | Autenticación de la aplicación | 400 con credenciales falsas |
 
Según la documentación oficial, mientras la aplicación está en revisión (hasta 3 días hábiles) la emisión de tokens devuelve errores.
 
## 3. Instalación y ejecución
 
### 3.1 Requisitos
 
- Python 3 (probado con 3.13) y Git.
- Un proyecto de Google Cloud con BigQuery (alcanza el modo sandbox) y la CLI de Google Cloud (`gcloud` y `bq`).
- Para la fuente real: una aplicación aprobada en Mercado Libre Developers.
 
### 3.2 Instalar dependencias
 
```bash
git clone <URL-del-repositorio>
cd 202612-meli-etl
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
 
### 3.3 Configurar
 
**Parámetros** en `config/config.yaml`:
 
| Clave | Qué controla |
|---|---|
| `proyecto.gcp_project_id`, `proyecto.dataset` | Destino en BigQuery |
| `mercadolibre.site_id`, `busqueda`, `categoria` | Qué se busca |
| `mercadolibre.modelo_objetivo` | Modelo que se registra en cada corrida |
| `mercadolibre.condicion_valor` | Condición aceptada (`new`) |
| `extraccion.tamano_pagina` | Registros por página; debe ser 50 (lo exige la consigna) |
| `api.base_url`, `api.timeout_segundos`, `api.endpoints` | Dirección y rutas de la API |
| `moneda.origen`, `moneda.destino` | Par de la cotización |
| `reintentos.*` | Cantidad y esperas de los reintentos |
| `tablas.*` | Nombres de las tablas |
 
También se leen `condicion_nueva_id`, `tamano_lote_detalle` (hasta 20) y `max_registros_por_corrida` (tope de publicaciones leídas). Todavía sin uso: `atipicos.factor_iqr` (la regla usa 1,5 fijo) y las rutas de catálogo.
 
**Credenciales.** Copiar `.env.example` a `.env` y completar `MELI_CLIENT_ID` y `MELI_CLIENT_SECRET`. El `.env` no se versiona y los secretos no aparecen en logs ni mensajes de error. Para Google Cloud, autenticarse con credenciales de aplicación (por ejemplo, `gcloud auth application-default login`).
 
### 3.4 Crear las tablas
 
```bash
bq mk --dataset --location=US meli
bq query --use_legacy_sql=false < sql/ddl.sql
```
 
### 3.5 Ejecutar
 
```bash
# Regenerar las respuestas de prueba (datos sintéticos, semilla fija)
python tools/generar_contratos.py
 
# En seco con respuestas de prueba: extrae y transforma, pero no carga
python -m etl.pipeline --fuente contrato
 
# Con respuestas de prueba, cargando a BigQuery
python -m etl.pipeline --fuente contrato --cargar
 
# API real (requiere credenciales aprobadas)
python -m etl.pipeline --fuente real --cargar
```
 
Cada ejecución imprime `job_run`, extraídos, descartados (con el detalle por motivo), transformados y cargados. La fuente `simulada` (por defecto) es el generador básico anterior, que no pasa por la extracción. Sin credenciales operativas, la fuente real se detiene antes de extraer; con `--cargar`, la corrida queda registrada como `FAILED` con su código.
 
### 3.6 Consultar, probar y explorar
 
```bash
bq query --use_legacy_sql=false < sql/queries.sql   # las respuestas
python -m pytest tests -q                           # pruebas (31)
```
 
Para el notebook: `pip install -r requirements-notebook.txt` y abrir `notebooks/exploracion.ipynb`.
 
## 4. Modelo de datos
 
Dos tablas. `logs_executions` es el control operativo (una fila por corrida) y `listings` el detalle analítico (una fila por publicación y por corrida). Se unen por `job_run`.
 
```sql
CREATE TABLE IF NOT EXISTS meli.logs_executions (
  job_run            DATETIME NOT NULL,
  inicio             DATETIME,           -- Timestamp de inicio de ejecución
  fin                DATETIME,           -- Timestamp de finalización de ejecución
  duracion_segundos  INT64,
  estado             STRING,             -- SUCCESS, PARTIAL, EMPTY o FAILED
  fuente             STRING,             -- Fuente de datos: API o SIMULATED
  modelo_objetivo    STRING,             -- Modelo target en la corrida (x ej: Samsung Galaxy A17)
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
  tipo_cambio_ars_usd   NUMERIC,            -- Cotización usada en la corrida para convertir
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
- `data_source` y `fuente` identifican si cada fila y cada corrida son simuladas o de la API.
 
## 5. Resolución de las cinco preguntas
 
> Todos los resultados son **simulados**: salen de una corrida de las respuestas de prueba (137 publicaciones leídas, 23 descartadas, 114 cargadas). Cada consulta lee la **última corrida exitosa de la API** y, si no existe ninguna, la última simulada: una simulación posterior nunca pisa una corrida real. El archivo completo es `sql/queries.sql`; abajo se muestra solo el cuerpo de cada una (en el archivo cada consulta antepone la CTE `ultima`, que resuelve esa regla).
 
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
- **Inferencia:** la documentación oficial indica que `sold_quantity` no aparece sin el token del dueño de la publicación. Si con la API real no viene, la respuesta es "no disponible" y el resultado simulado de arriba solo prueba la mecánica. Un dato faltante nunca se reemplaza por 0.
 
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
 
- **Dos tablas y no más.** Control operativo y análisis tienen granularidades distintas. Se descartó una tabla de cotizaciones (el tipo de cambio queda en cada publicación y permite reproducir los cálculos) y una de vendedores (sus transacciones totales no miden las ventas del modelo).
- **Una foto por corrida.** No se actualizan filas: cada corrida agrega las suyas con el mismo `job_run`. BigQuery sandbox no admite DML y el histórico queda disponible.
- **Vacío antes que inventar.** Ventas, categoría, modelo y logística quedan vacíos cuando la fuente no los informa; el valor original se conserva junto al interpretado.
- **Precios normalizados** en pesos y en dólares para toda publicación, así se promedia sobre una sola columna.
- **Cotización:** la última disponible a la fecha del `job_run`. No se guarda una fecha de cotización aparte.
- **Atípicos** marcados, nunca borrados.
- **Fuente identificada** en cada fila y cada corrida, y consultas que priorizan la corrida real sobre la simulada.
- **Una sola extracción para la API real y las respuestas de prueba.** `FuenteHTTP` y `FuenteArchivos` ofrecen las mismas operaciones; cuando haya credenciales, cambia la fuente y no la lógica.
- **Solo los endpoints de la consigna.** No se consulta `/categories` ni se hace scraping del sitio.
- **Lectura de "solo nuevas":** condición "nuevo", pedida en la búsqueda y revalidada sobre el detalle de cada publicación. No es una carga incremental contra corridas anteriores.
- **Catálogo de productos: no implementado.** La documentación oficial describe el catálogo (`/products/search`) como otra forma de llegar a las publicaciones. Queda como mejora declarada: está fuera de los cuatro endpoints de la consigna y su forma de respuesta no se pudo comprobar. Las rutas figuran en `config.yaml` sin uso.
 
### 6.2 Calidad de datos y trazabilidad
 
- **Descartes contados por motivo** y sumados en `logs_executions.descartados`: sin identificador, duplicadas (por `item_id`), no nuevas según la búsqueda, error en el detalle, no nuevas según el detalle y otra categoría. En la última corrida de prueba: 6 duplicadas, 6 no nuevas en la búsqueda, 3 con error en el detalle, 3 no nuevas en el detalle y 5 de otra categoría (accesorios), de 137 leídas.
- **Condición revalidada:** se pide "nuevo" en la búsqueda y se vuelve a comprobar sobre el detalle (condición y atributo `ITEM_CONDITION`), porque reacondicionado y caja abierta no son nuevos.
- **Categoría:** se descarta lo que trae una categoría distinta de la configurada; una publicación sin categoría en la respuesta no se descarta.
- **Precios en cero o negativos** pasan a vacío.
- **Garantía** normalizada, con prueba automática para cada caso (mayúsculas, tildes, negaciones).
- **Ventas faltantes** quedan vacías; si la API devolviera 0 en todas las publicaciones, el resultado no se consideraría representativo.
 
### 6.3 Manejo de errores
 
- **Reintentos** (`etl/http_client.py`): ante 429 y errores 5xx, y también ante timeouts y cortes de conexión, con espera exponencial con variación aleatoria y respetando `Retry-After`. Parámetros en `config/config.yaml`. 403 y 404 no se reintentan. Un error dentro de un lote de detalle no corta la corrida: esa publicación se descarta y se cuenta.
- **Estados de corrida:** `SUCCESS`, `EMPTY` (sin publicaciones elegibles) y `FAILED` (con código). `PARTIAL` está contemplado y no implementado.
- **Códigos de error:** el registro guarda solo el código, nunca el texto del error ni valores de configuración.
 
| Código | Significado |
|---|---|
| `CFG-101` | `tamano_pagina` distinto de 50 |
| `CFG-102` | Falta una sección obligatoria en `config.yaml` |
| `CFG-103` | Falta una variable de entorno (se nombra la variable, nunca su valor) |
| `AUT-101` | El pedido de token respondió con un error HTTP |
| `AUT-102` | Timeout o sin conexión al pedir el token |
| `AUT-103` | La respuesta no trae el token |
| `AUT-104` | La respuesta del token no es un JSON válido |
| `EXT-101` | La cotización respondió con un error HTTP |
| `EXT-102` | Cotización ausente o inválida |
| `EXT-201` | La búsqueda respondió con un error HTTP |
| `EXT-301` | El detalle respondió con un error HTTP |
| `EXT-302` | El detalle no tiene el formato esperado |
| `EXT-401` | `/currencies` respondió con un error HTTP |
| `EXT-402` | Una moneda de la configuración no la reconoce la API |
| `EXT-503` | Timeout o corte de conexión agotados los reintentos |
| `EXT-601` | La respuesta no es un JSON válido o no tiene el formato esperado |
| `EXT-501` | Falta un archivo de respuestas de prueba |
| `ETL-900` | Error no previsto |
 
### 6.4 Limitaciones y premisas
 
1. **No hay datos reales.** Lo cargado y las respuestas de la sección 5 son simulados.
2. **No hubo pruebas de campo.** La aplicación no se aprobó a tiempo y no se pudo operar con token. La extracción se probó con respuestas sintéticas que imitan la forma documentada; la de la búsqueda es la menos segura, porque la documentación oficial la muestra con ejemplos históricos.
3. **Autenticación sin verificar.** El pedido de token usa el flujo de aplicación (`client_credentials`), que la documentación oficial describe para los recursos propios de la aplicación. Que alcance para leer búsquedas públicas, y el formato exacto del pedido, quedan por verificar.
4. **Cotización:** se asume el formato documentado con el encabezado `x-format-new: true` (campo `rate`, en dólares por peso). Como la documentación indica que sin ese encabezado el formato puede ser otro, el código acepta también un nombre de campo alternativo (`ratio`). La cotización vigente todos los días y su sentido son hipótesis hasta la primera respuesta real. La cotización de prueba (0,0007 dólares por peso) es una estimación propia.
5. **Ventas por publicación:** según la documentación oficial, `sold_quantity` no aparece sin el token del dueño. Las respuestas sintéticas lo incluyen en cerca del 70 % de las publicaciones para ejercitar la pregunta 5.2; con la API real puede no venir y la respuesta sería "no disponible".
6. **Universo con variantes:** el precio promedio junta equipos A17 de distinto precio.
7. **Precios sintéticos:** los rangos en pesos son una estimación propia, orientada por precios públicos de tiendas consultadas en diciembre de 2026.
8. **`category_id`:** que la API lo devuelva es una hipótesis; si no viene, la publicación se carga y no se filtran accesorios.
9. **Posibles restricciones de acceso (inferencia).** La documentación oficial no lista la búsqueda por palabra clave entre los recursos vigentes y marca algunos campos como visibles solo para el dueño. Con credenciales reales, la búsqueda o el detalle podrían responder con errores de acceso. En ese caso la corrida queda como `FAILED` con su código (por ejemplo, `EXT-201` o `EXT-301`) y no se cargan datos.
10. **Errores de configuración** (por ejemplo, una variable de entorno ausente) cortan antes de empezar y no dejan fila en `logs_executions`. Las fallas de extracción, de token o de carga sí quedan como `FAILED` con su código.
11. **Datos sintéticos:** 131 publicaciones distintas y 137 apariciones, con duplicados, usados, accesorios, precios en cero, monedas distintas y errores sembrados a propósito (detalle en `fixtures/api/CASOS.md`).
12. **Sin nombre del vendedor.** El modelo guarda `seller_id`, que viene en el detalle de la publicación, pero no el nombre de usuario (`nickname`). Según la documentación oficial, ese dato está en `/users`, que no es uno de los cuatro endpoints de la consigna. Las cinco preguntas se responden con el identificador (premisa P-20).
 
El detalle de cada premisa y su nivel de evidencia está en [`docs/premisas.md`](docs/premisas.md).
 
### 6.5 Mejoras posibles
 
- Incorporar `/users/bulk` para guardar el nombre de usuario (`nickname`) de cada vendedor en una tabla por `job_run`; hoy solo se guarda `seller_id` (premisa P-20).
- Validar la extracción con credenciales aprobadas y ajustar el mapeo a las respuestas reales.
- Implementar el catálogo de productos como alternativa de búsqueda.
- Guardar los códigos HTTP de cada endpoint como evidencia de la corrida.
- Registrar también los errores de configuración e implementar el estado `PARTIAL`.
- Pruebas del manejo de errores HTTP (403, 429, timeout) con respuestas simuladas.
- Refinar el universo por atributos del modelo (red, color, memoria).
- Alertar cuando todas las ventas de una corrida lleguen en cero.
 
## 7. Visualización de resultados
 
- **Notebook** (`notebooks/exploracion.ipynb`, hecho): muestra las cinco respuestas leyendo de BigQuery.
- **Looker Studio** (pendiente, opcional en la consigna): tablero conectado a BigQuery, con una página y un gráfico por pregunta:
  1. Barras: vendedores con más de una publicación y su cantidad.
  2. Indicador: promedio de ventas por vendedor, con `vendedores_con_dato`.
  3. Indicador: precio promedio en USD, con y sin atípicos.
  4. Indicador: porcentaje con garantía, con los dos denominadores.
  5. Barras: publicaciones por logística y porcentaje con envío gratis.
 
  Mientras los datos sean simulados, el tablero lleva un rótulo visible: "Datos simulados".
 