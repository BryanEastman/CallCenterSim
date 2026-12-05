WITH state_log AS (
    SELECT agent_state_id 
        , agent_id
        , agent_state
        , state_time_cst
        , DATE_TRUNC('hour', state_time_cst) state_hour_cst
        , DATE_TRUNC('day', state_time_cst) state_day_cst
    FROM {{ ref('stg_agentstate') }}
)

SELECT *
FROM state_log s
   