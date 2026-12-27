-- Every EU country and both aggregates, from Eurostat.
-- The ranking covers the countries that use the euro and have data in their latest month.
-- in_euro: the country used the euro that month (older editions rank with it).
WITH parsed AS (
    SELECT
        date,
        value,
        regexp_extract(series_id, '^estat_hicp_(headline|core)_(.+)$', 1) AS measure,
        upper(regexp_extract(series_id, '^estat_hicp_(headline|core)_(.+)$', 2)) AS geo
    FROM stg_observations
    -- Headline and core only: the components (energy, food...) have their own mart.
    WHERE source = 'eurostat' AND regexp_matches(series_id, '^estat_hicp_(headline|core)_')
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

euro_countries AS (
    SELECT
        date,
        geo,
        headline
    FROM by_country
    INNER JOIN int_countries USING (geo)
    WHERE euro_since <= date AND headline IS NOT NULL
),

ranked AS (
    SELECT
        date,
        geo,
        rank() OVER (ORDER BY headline DESC) AS position
    FROM euro_countries
    WHERE date = (SELECT max(date) FROM euro_countries)
)

SELECT
    by_country.date,
    by_country.geo,
    int_countries.geo_name_es,
    by_country.headline,
    by_country.core,
    ranked.position AS rank_headline_latest,
    coalesce(int_countries.euro_since <= by_country.date, FALSE) AS in_euro
FROM by_country
LEFT JOIN int_countries USING (geo)
LEFT JOIN ranked ON by_country.date = ranked.date AND by_country.geo = ranked.geo
ORDER BY by_country.date, by_country.geo
