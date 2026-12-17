-- Répartition globale des couleurs de marque.
SELECT brand_family, COUNT(*) AS n,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM brands
GROUP BY brand_family
ORDER BY n DESC;
