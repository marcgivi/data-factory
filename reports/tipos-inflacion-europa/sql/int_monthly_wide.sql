-- ECB series, one column each and one row per month.
SELECT
    date,
    max(value) FILTER (series_id = 'ecb_euribor_12m') AS euribor_12m,
    max(value) FILTER (series_id = 'ecb_euribor_3m') AS euribor_3m,
    max(value) FILTER (series_id = 'ecb_dfr') AS dfr,
    max(value) FILTER (series_id = 'ecb_mro') AS mro,
    max(value) FILTER (series_id = 'ecb_mlf') AS mlf,
    max(value) FILTER (series_id = 'ecb_hicp_ea_headline') AS ea_headline,
    max(value) FILTER (series_id = 'ecb_hicp_ea_core') AS ea_core,
    max(value) FILTER (series_id = 'ecb_hicp_es_headline') AS es_headline,
    max(value) FILTER (series_id = 'ecb_hicp_es_core') AS es_core
FROM stg_observations
WHERE source = 'ecb'
GROUP BY date
