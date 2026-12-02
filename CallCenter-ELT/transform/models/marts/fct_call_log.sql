WITH calls AS (
    SELECT call_log_id 
        , "call id"
        , "call state"
        , "call direction"
        , "handled by"
        , arrival_datetime_cst
        , handled_datetime_cst
        , canceled_datetime_cst
        , completed_datetime_cst
        , DATE_TRUNC('hour', arrival_datetime_cst) arrival_hour_cst
        , DATE_TRUNC('day', arrival_datetime_cst) arrival_day_cst
    FROM {{ source ('silver', 'stg_calls') }} 
)

, calendar AS (
    SELECT date
        , weekday_name
    FROM {{ source('silver', 'stg_calendar') }}
)

SELECT *
FROM calls c 
    LEFT JOIN calendar cal ON cal.date = c.arrival_day_cst