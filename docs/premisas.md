# Premisas y validaciones

Estado al 16/12/2026. Cada premisa dice qué se asume, cómo se valida y qué se decide según el resultado. Estas validaciones forman parte de los hallazgos de la entrega.

**Niveles de evidencia**

| Nivel | Significado |
|---|---|
| Verificado | Probado en una llamada real o en un resultado reproducible de este repositorio |
| Documentación | Dicho por la documentación oficial de Mercado Libre; no probado contra la API |
| Hipótesis | Supuesto propio, sin probar |
| Estimación | Valor aproximado propio, con supuestos declarados |
| Decisión | Elección de diseño |

## P-01. Cotización ARS a USD: se usa la última disponible a la fecha del `job_run`

- **Nivel:** Decisión sobre una hipótesis no verificada.
- **Regla:** la cotización es la del día del `job_run`; si ese día no hay (por ejemplo, un sábado), se usa la última disponible. No se guarda una columna de fecha de cotización. La tasa usada queda en cada fila (`tipo_cambio_ars_usd`), lo que permite reproducir los cálculos.
- **Qué no se sabe:** si el valor se actualiza los fines de semana y qué campo trae la cotización. La documentación muestra `rate` (con `inv_rate` y `creation_date`) usando el encabezado `x-format-new: true`; el código acepta `rate` o `ratio` y asume dólares por peso.
- **Evidencia:** `/currency_conversions/search?from=ARS&to=USD` responde **401 sin token** (verificado el 15/12), por lo que no se pudo probar.
- **Prueba pendiente (requiere token):** pedir la cotización con `x-format-new: true`, guardar la respuesta completa, anotar el nombre del campo y su sentido, y repetir en día hábil y en fin de semana.
- **Límite:** la prueba de fin de semana no se completa antes de la entrega; queda declarada como hipótesis.

## P-02. Precios normalizados en pesos y en dólares

- **Nivel:** Decisión.
- `listings` guarda `precio_ars` y `precio_usd` para toda publicación, sin importar la moneda en que se publicó, de modo que los promedios usan una sola columna.
- Una publicación en una tercera moneda queda con ambas columnas vacías. Un precio en cero, negativo o ausente también queda vacío.
- **Nota:** la categoría de celulares admite solo pesos según la API (verificado el 09/12), por lo que las publicaciones en dólares son un caso de borde.

## P-03. Nombres de campos

- **Nivel:** Decisión.
- `moneda_publicacion`, `precio_publicacion`, `tipo_cambio_ars_usd`, `garantia_estado` (si, no, desconocido), `garantia_cruda`, `envio_*`, `ventas_declaradas`, `ventas_crudas` y `data_source`.
- Tablas en inglés (`listings`, `logs_executions`) y columnas en español: mezcla deliberada.

## P-04. Modelo de datos: dos tablas

- **Nivel:** Decisión.
- `logs_executions`: una fila por ejecuciÃ³n (control operativo). `listings`: una fila por publicación y por ejecuciÃ³n (análisis). Se unen por `job_run`.
- No hay tabla de cotizaciones (la tasa va en cada fila) ni de vendedores.
- **Motivo de no tener vendedores:** las transacciones totales de un vendedor incluyen accesorios y otros productos; no miden las ventas del modelo analizado. Se prefiere no mostrar un dato secundario sin saber qué mide.
- **Costo asumido:** la pregunta 2 depende solo de `ventas_declaradas` por publicación. Si la API no la entrega, la respuesta es "no disponible".

## P-05. Pregunta 2: promedio de ventas por seller

- **Nivel:** Decisión. Se entregan las dos lecturas.
- **Lectura principal:** suma de ventas por vendedor, promediada entre vendedores.
- **Lectura alternativa:** promedio de ventas por publicación dentro de cada vendedor.
- **Limitación:** la suma cuenta solo publicaciones con dato y subestima a los vendedores con pocas publicaciones informadas. Se informa `vendedores_con_dato`. Las publicaciones sin vendedor se excluyen.
- **Evidencia:** según la documentación oficial, `sold_quantity` no aparece sin token del dueño de la publicación; en recursos públicos puede ser referencial. No está probado contra la API. Un dato faltante nunca se reemplaza por 0.

## P-06. Universo: Samsung Galaxy A17, todas sus variantes

- **Nivel:** Decisión.
- **Criterio:** el cliente del caso es un best seller; un best seller se explica mejor con un modelo masivo que con uno premium.
- **Evidencia (la máxima encontrada; no es un ranking oficial):** prensa de noviembre de 2026 y listados de la plataforma muestran al A17 como continuador del A16, líder de ventas en 2026. No existe un ranking oficial por modelo.
- **Variantes:** 4G, 5G y otras forman parte del universo. No se segmenta por red ni por color, para no dejar atributos parciales. El promedio de la pregunta 3 mezcla variantes de distinto precio y así se declara.
- **Pendiente:** buscar los identificadores de línea y modelo del A17 en la API y validar con token cuántas publicaciones nuevas devuelve.

## P-07. Categoría de la publicación

- **Nivel:** Hipótesis.
- `category_id` se guarda en `listings`, sin consultar `/categories` (la consigna limita los endpoints a cuatro). Se usa para descartar accesorios que caen en otra categoría.
- Si la respuesta de la API no trae la categoría, la publicación **no se descarta**: se carga con la categoría vacía. En ese caso no se filtran accesorios.
- **Pendiente:** confirmar con token que `/search` o `/items/bulk` devuelven `category_id`.

## P-08. Zona horaria del `job_run`

- **Nivel:** Decisión: UTC.
- La consigna pide un campo de fecha y hora con el mismo valor por ejecuciÃ³n y no menciona la zona. UTC es práctica general, no una exigencia.
- `DATETIME` de BigQuery no guarda la zona; se declara en el README y se convierte a hora local al mostrar.

## P-09. Método de envío

- **Nivel:** Decisión.
- Los métodos de envío (pregunta 5) se responden con `envio_logistica` (Full, Colecta, Flex, Places, Drop off, Otro). `envio_modo` (me2, me1, custom, not_specified) se guarda, pero no se tabula en la respuesta.
- **Evidencia:** los nombres comerciales salen de la documentación oficial de Mercado Envíos y de los horarios de despacho (`fulfillment` = Full, `cross_docking` = Colecta, `xd_drop_off` = Places, `self_service` = Flex, `drop_off` = Drop off). La equivalencia no está probada con respuestas reales.
- "Otro" agrupa las publicaciones con logística no especificada; "Sin dato", las que no traen bloque de envío.

## P-10. Las consultas leen la ejecuciÃ³n de la API antes que la simulada

- **Nivel:** Decisión (resuelta).
- Cada consulta usa la última ejecuciÃ³n exitosa de la API; si no existe ninguna, la última exitosa simulada. Una simulación posterior no puede pisar una ejecuciÃ³n real.
- **Verificado** con las seis consultas sobre la ejecuciÃ³n de respuestas de prueba.

## P-11. Una sola extracción para la API real y las respuestas de prueba

- **Nivel:** Decisión.
- `FuenteHTTP` y `FuenteArchivos` ofrecen las mismas operaciones (monedas, cotización, búsqueda por página, detalle por lote). La lógica de paginado, filtros, descartes y mapeo es la misma para ambas.
- **Límite:** las respuestas de prueba son una imitación de la forma documentada. La ejecución contra la API real **no está comprobada**.

## P-12. Respuestas de prueba simuladas

- **Nivel:** Estimación (precios y cotización) y Documentación (forma de los campos).
- La forma de los campos sale de la documentación oficial. La de la búsqueda es la menos segura: se basa en ejemplos históricos de la documentación.
- Los precios en pesos (128 GB: 255.000 a 430.000; 256 GB: 380.000 a 600.000) son una estimación propia a partir de precios publicados por seguidores de precios y tiendas, no de Mercado Libre. La cotización de prueba (0,0007 dólares por peso) también es una estimación propia.
- Las respuestas incluyen casos borde sembrados a propósito (duplicados, usados, accesorios, monedas distintas, precios en cero, vendedores vacíos, errores en el detalle y garantías escritas de varias formas). El detalle está en `fixtures/api/CASOS.md`.
- `sold_quantity` se incluye en cerca del 70 % de las publicaciones para ejercitar la pregunta 2; según la documentación, con la API real puede no venir.

## P-13. "Solo publicaciones nuevas"

- **Nivel:** Decisión.
- Se interpreta como condición "nuevo", no como carga incremental respecto de ejecuciones anteriores.
- Se pide "nuevo" en la búsqueda y se **revalida sobre el detalle** (condición y atributo `ITEM_CONDITION`). Reacondicionado y caja abierta no son nuevos.
- **Evidencia:** la categoría de celulares tiene el valor "caja abierta" para `ITEM_CONDITION`, que la documentación no muestra (verificado el 09/12).

## P-14. Descartes contados por motivo

- **Nivel:** Decisión.
- Motivos: sin identificador, duplicada, no nueva según la búsqueda, error en el detalle, no nueva según el detalle y otra categoría. La suma queda en `logs_executions.descartados`.
- Un error dentro de un lote de detalle (por ejemplo, 404 o 403 de una publicación) no corta la ejecuciÃ³n: se descarta y se cuenta.
- **Verificado** en la última ejecuciÃ³n de prueba: 137 leídas, 23 descartadas, 114 cargadas.

## P-15. Endpoint de detalle: `/items/bulk`

- **Nivel:** Documentación.
- La consigna nombra `/items`. La documentación oficial indica que el multiget `/items?ids=` está en deprecación y que se debe usar `/items/bulk?ids=` (hasta 20 identificadores por llamada, con un código de estado por elemento).

## P-16. Catálogo como respaldo

- **Nivel:** Hipótesis, no implementada.
- Si la búsqueda siguiera devolviendo 403 con credenciales aprobadas, la alternativa sería el catálogo de productos. Sus rutas están en `config.yaml`, sin uso, y fuera de los cuatro endpoints de la consigna.

## P-17. Autenticación de la aplicación

- **Nivel:** Hipótesis.
- El pedido de token usa el flujo `client_credentials`, documentado para recursos propios de la aplicación. Que alcance para leer búsquedas públicas en Argentina, y el formato exacto del pedido, no están verificados.
- Según la documentación oficial, mientras la aplicación está en revisión (hasta 3 días hábiles) la emisión de tokens devuelve errores.

## P-18. Evidencia de acceso a la API (15/12/2026, sin credenciales aprobadas)

- **Nivel:** Verificado.

| Endpoint | Respuesta |
|---|---|
| `/currencies/ARS` | 200 |
| `/currency_conversions/search?from=ARS&to=USD` | 401 |
| `/sites/MLA/search` | 403 |
| `/oauth/token` con credenciales falsas | 400 |

- El código traduce estas respuestas a códigos de error propios (`AUT-101`, `EXT-101`, `EXT-201`) y registra la ejecuciÃ³n como `FAILED`.