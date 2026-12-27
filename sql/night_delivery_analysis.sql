-- Night vs. Day Delivery Analysis (MySQL-compatible)
-- Tables needed: raw_orders, experiment_assignments

WITH cleaned_orders AS (
    SELECT
        order_id,
        user_id,
        LOWER(TRIM(city)) AS city_clean,
        DATE_ADD(order_timestamp_utc, INTERVAL 330 MINUTE) AS order_ts_ist,
        gmv,
        refund_amount,
        cm_pre_pkg_store,
        is_on_time,
        status,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY order_timestamp_utc DESC
        ) AS rn
    FROM raw_orders
    WHERE status = 'delivered'
),
deduped_orders AS (
    SELECT
        order_id,
        user_id,
        city_clean,
        order_ts_ist,
        gmv,
        refund_amount,
        cm_pre_pkg_store,
        is_on_time,
        CASE
            WHEN HOUR(order_ts_ist) >= 22 OR HOUR(order_ts_ist) < 6 THEN 1
            ELSE 0
        END AS is_night
    FROM cleaned_orders
    WHERE rn = 1
      AND order_ts_ist >= '2026-09-28 00:00:00'
)

-- Q1: Total delivered orders
SELECT COUNT(*) AS delivered_orders
FROM deduped_orders;