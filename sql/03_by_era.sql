-- Évolution par période de création : saturation, nombre de couleurs, part du bleu.
SELECT era,
       COUNT(*) AS n,
       ROUND(AVG(saturation), 3) AS avg_saturation,
       ROUND(AVG(n_colors), 2) AS avg_colors,
       ROUND(100.0 * AVG(CASE WHEN brand_family = 'blue' THEN 1 ELSE 0 END), 1) AS pct_blue,
       ROUND(100.0 * AVG(CASE WHEN brand_family IN ('black','gray','white') THEN 1 ELSE 0 END), 1) AS pct_monochrome
FROM brands
WHERE era IS NOT NULL
GROUP BY era
ORDER BY MIN(founded);
