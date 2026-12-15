-- P1: vendedores con más de una publicación
SELECT seller_id, COUNT(*) AS publicaciones
FROM meli.listings
WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS')
GROUP BY seller_id
HAVING COUNT(*) > 1
ORDER BY publicaciones DESC, seller_id;

-- P2 (principal): promedio de ventas por vendedor = suma por vendedor, promediada entre vendedores
WITH ventas_por_vendedor AS (
  SELECT seller_id, SUM(ventas_declaradas) AS ventas
  FROM meli.listings
  WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS')
    AND ventas_declaradas IS NOT NULL
  GROUP BY seller_id
)
SELECT ROUND(AVG(ventas), 2) AS promedio_ventas_por_vendedor, COUNT(*) AS vendedores_con_dato
FROM ventas_por_vendedor;

-- P2 (secundaria): promedio de ventas por publicación, dentro de cada vendedor
SELECT seller_id,
       COUNT(ventas_declaradas) AS publicaciones_con_dato,
       ROUND(AVG(ventas_declaradas), 2) AS promedio_por_publicacion
FROM meli.listings
WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS')
GROUP BY seller_id
HAVING COUNT(ventas_declaradas) > 0
ORDER BY promedio_por_publicacion DESC;

-- P3: precio promedio en USD, sin atípicos como cifra principal
SELECT ROUND(AVG(IF(NOT es_atipico, precio_usd, NULL)), 2) AS promedio_sin_atipicos,
       ROUND(AVG(precio_usd), 2) AS promedio_crudo,
       COUNTIF(es_atipico) AS atipicos
FROM meli.listings
WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS')
  AND precio_usd IS NOT NULL;

-- P4: porcentaje de publicaciones con garantía
SELECT ROUND(100 * COUNTIF(garantia_estado = 'si') / COUNT(*), 2) AS pct_con_garantia_sobre_total,
       ROUND(100 * COUNTIF(garantia_estado = 'si') / NULLIF(COUNTIF(garantia_estado != 'desconocido'), 0), 2) AS pct_sobre_las_que_informan,
       COUNTIF(garantia_estado = 'desconocido') AS desconocidas
FROM meli.listings
WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS');

-- P5: métodos de envío
SELECT COALESCE(envio_logistica, 'Sin dato') AS envio_logistica,
       COUNT(*) AS publicaciones,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct,
       ROUND(100 * COUNTIF(envio_gratis) / COUNT(*), 2) AS pct_envio_gratis
FROM meli.listings
WHERE job_run = (SELECT MAX(job_run) FROM meli.logs_executions WHERE estado = 'SUCCESS')
GROUP BY 1
ORDER BY publicaciones DESC;