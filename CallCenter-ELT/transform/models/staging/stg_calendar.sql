WITH dates AS (
    SELECT day_hour
    FROM generate_series(
        TIMESTAMP '2026-01-01 00:00:00'
        , TIMESTAMP '2027-01-01 00:00:00'
        , INTERVAL '1 hour') AS t(day_hour)
)
SELECT day_hour 
    , DATE(d.day_hour) date
	, WEEK (d.day_hour) week_number
    , DATE_TRUNC('week', d.day_hour) date_week
    , DATE_TRUNC('month', d.day_hour) date_month
    , DATE_TRUNC('quarter', d.day_hour) date_quarter
    , DATE_TRUNC('year', d.day_hour) date_year
    , DAYOFWEEK(d.day_hour) weekday_number
    , DAYNAME(d.day_hour) weekday_name
FROM dates d