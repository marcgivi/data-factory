-- Spain's CPI with INE's own definitions (its core excludes unprocessed food and energy).
-- Only for the note that compares it with the harmonised index (IPCA).
SELECT
    date,
    max(value) FILTER (series_id = 'ine_ipc_es') AS ipc,
    max(value) FILTER (series_id = 'ine_ipc_core_es') AS ipc_core
FROM stg_observations
WHERE source = 'ine'
GROUP BY date
ORDER BY date
