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
        , CASE
            WHEN call_direction = 'inbound'
                THEN arrival_datetime_cst
            WHEN call_direction = 'outbound'
                THEN handled_datetime_cst
        END AS call_start_cst
        , COALESCE(canceled_datetime_cst, completed_datetime_cst) call_end_cst
        , DATE_TRUNC('hour', arrival_datetime_cst) arrival_hour_cst -- should I even do these truncs here if I have a date spine?
        , DATE_TRUNC('day', arrival_datetime_cst) arrival_day_cst
    FROM {{ ref('stg_calls') }} 
)

SELECT *
    , DATE_DIFF('second', call_start_cst, call_end_cst) call_length_seconds
    , DATE_DIFF('second', handled_datetime_cst, completed_datetime_cst) handle_time_seconds
    , DATE_DIFF('second', arrival_datetime_cst, COALESCE(handled_datetime_cst, canceled_datetime_cst)) seconds_in_queue
    , CASE 
        WHEN call_direction = 'inbound' 
            AND canceled_datetime_cst IS NOT NULL
            THEN TRUE
            ELSE FALSE
        END AS is_abandoned
FROM calls c 
