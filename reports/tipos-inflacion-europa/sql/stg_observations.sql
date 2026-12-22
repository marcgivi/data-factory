-- One row per series and month.
SELECT
    series_id,
    date,
    value,
    source
FROM staging
