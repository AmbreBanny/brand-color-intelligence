-- Part de chaque famille de couleur dans chaque secteur.
SELECT sector, brand_family,
       COUNT(*) AS n,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY sector), 1) AS pct
FROM brands
GROUP BY sector, brand_family
ORDER BY sector, n DESC;
