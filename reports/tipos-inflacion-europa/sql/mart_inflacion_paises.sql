-- Every EU country and both aggregates, from Eurostat.
-- The ranking covers the latest month and only countries that use the euro and have data.
WITH parsed AS (
    SELECT
        date,
        value,
        regexp_extract(series_id, '^estat_hicp_(headline|core)_(.+)$', 1) AS measure,
        upper(regexp_extract(series_id, '^estat_hicp_(headline|core)_(.+)$', 2)) AS geo
    FROM stg_observations
    WHERE source = 'eurostat'
),

by_country AS (
    SELECT
        date,
        geo,
        max(value) FILTER (measure = 'headline') AS headline,
        max(value) FILTER (measure = 'core') AS core
    FROM parsed
    GROUP BY date, geo
),

ranked AS (
    SELECT
        date,
        geo,
        rank() OVER (ORDER BY headline DESC) AS position
    FROM by_country
    INNER JOIN int_countries USING (geo)
    WHERE
        date = (SELECT max(date) FROM by_country)
        AND euro_since <= date
        AND headline IS NOT NULL
)

SELECT
    by_country.date,
    by_country.geo,
    int_countries.geo_name_es,
    by_country.headline,
    by_country.core,
    ranked.position AS rank_headline_latest
FROM by_country
LEFT JOIN int_countries USING (geo)
LEFT JOIN ranked ON by_country.date = ranked.date AND by_country.geo = ranked.geo
ORDER BY by_country.date, by_country.geo
