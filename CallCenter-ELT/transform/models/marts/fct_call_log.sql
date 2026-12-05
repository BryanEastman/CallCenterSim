WITH calls AS (
    SELECT call_log_id 
        , call_id
        , call_state
        , call_direction
        , handled_by
        , arrival_datetime_cst
        , handled_datetime_cst
        , canceled_datetime_cst
        , completed_datetime_cst
        , DATE_TRUNC('hour', arrival_datetime_cst) arrival_hour_cst
        , DATE_TRUNC('day', arrival_datetime_cst) arrival_day_cst
    FROM {{ ref('stg_calls') }} 
)

SELECT *
FROM calls c 
