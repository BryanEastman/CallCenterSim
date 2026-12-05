WITH call_log AS (
    SELECT "call id" call_id
    , LOWER("call state") call_state
    , LOWER("call direction") call_direction
    , "handled by" handled_by
    , TO_TIMESTAMP("arrival time"::BIGINT) arrival_datetime_cst
    , TO_TIMESTAMP("handled time"::BIGINT) handled_datetime_cst
    , TO_TIMESTAMP("canceled time"::BIGINT) canceled_datetime_cst
    , TO_TIMESTAMP("completed time"::BIGINT) completed_datetime_cst
    FROM {{ source('bronze', 'calls') }}
)

SELECT *
    , UUIDV7() AS call_log_id
FROM call_log