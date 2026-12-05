WITH calendar AS (
    SELECT *
    from {{ ref('stg_calendar') }}
)

SELECT *
FROM calendar