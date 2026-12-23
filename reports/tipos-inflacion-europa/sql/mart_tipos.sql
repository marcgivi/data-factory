-- Euribor (monthly average) and ECB policy rates (in force at month end).
SELECT
    date,
    euribor_12m,
    euribor_3m,
    dfr,
    mro,
    mlf
FROM int_monthly_wide
ORDER BY date
