-- Inflation of energy, food (with alcohol and tobacco) and services, from Eurostat.
-- Euro countries from the month they use the euro, plus the euro area.
WITH parsed AS (
    SELECT
        date,
        value,
        regexp_extract(series_id, '^estat_hicp_(energy|food|services)_(.+)$', 1) AS measure,
        upper(regexp_extract(series_id, '^estat_hicp_(energy|food|services)_(.+)$', 2)) AS geo
    FROM stg_observations
    WHERE source = 'eurostat' AND regexp_matches(series_id, '^estat_hicp_(energy|food|services)_')
)

SELECT
    parsed.date,
    parsed.geo,
    int_countries.geo_name_es,
    max(value) FILTER (measure = 'energy') AS energy,
    max(value) FILTER (measure = 'food') AS food,
    max(value) FILTER (measure = 'services') AS services
FROM parsed
INNER JOIN int_countries USING (geo)
WHERE parsed.geo = 'EA' OR int_countries.euro_since <= parsed.date
GROUP BY parsed.date, parsed.geo, int_countries.geo_name_es
ORDER BY parsed.date, parsed.geo
