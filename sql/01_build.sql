-- Table d'analyse : une ligne par entreprise ayant un logo analysé.
CREATE OR REPLACE TABLE brands AS
SELECT
    c.qid, c.name, c.country, c.founded, c.sitelinks,
    c.sector,
    CASE WHEN c.founded IS NULL THEN NULL
         WHEN c.founded < 1900 THEN 'avant 1900'
         ELSE CAST(FLOOR(c.founded / 20) * 20 AS INT) || '-' || CAST(FLOOR(c.founded / 20) * 20 + 19 AS INT) END AS era,
    l.brand_hex, l.brand_family, l.hue, l.saturation, l.lightness, l.n_colors
FROM companies c
JOIN logo_colors l USING (qid);
