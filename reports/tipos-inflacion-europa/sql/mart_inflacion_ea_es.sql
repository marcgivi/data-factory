-- Euro area and Spain, from the ECB: its euro-area core series goes back to 1999.
WITH long AS (
    SELECT date, 'EA' AS geo, ea_headline AS headline, ea_core AS core
    FROM int_monthly_wide
    UNION ALL
    SELECT date, 'ES' AS geo, es_headline AS headline, es_core AS core
    FROM int_monthly_wide
)

SELECT
    date,
    geo,
    headline,
    core
FROM long
WHERE headline IS NOT NULL OR core IS NOT NULL
ORDER BY date, geo
