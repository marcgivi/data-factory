-- How many points of euro-area inflation each part explains (Eurostat, percentage points).
-- The four parts add up to headline inflation, give or take rounding.
SELECT
    date,
    max(value) FILTER (series_id = 'estat_contrib_energy_ea') AS energy,
    max(value) FILTER (series_id = 'estat_contrib_food_ea') AS food,
    max(value) FILTER (series_id = 'estat_contrib_services_ea') AS services,
    max(value) FILTER (series_id = 'estat_contrib_goods_ea') AS goods
FROM stg_observations
WHERE source = 'eurostat' AND regexp_matches(series_id, '^estat_contrib_')
GROUP BY date
ORDER BY date
