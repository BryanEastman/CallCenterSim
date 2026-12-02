WITH state_log AS (
    SELECT agent_state_id 
        , "agent id"
        , "agent state"
        , state_time_cst
        , DATE_TRUNC('hour', state_time_cst) state_hour_cst
        , DATE_TRUNC('day', state_time_cst) state_day_cst
    FROM {{ source('silver', 'stg_agentstate')}}
)

, calendar AS (
    SELECT date
        , weekday_name
    FROM {{ source('silver', 'stg_calendar') }}
)

SELECT *
FROM state_log s
    LEFT JOIN calendar c ON s.state_day_cst = c.date 