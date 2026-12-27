-- Single-output Q1–Q12 Summary Query (MySQL 8.0+)
WITH cleaned_orders AS (
    SELECT
        order_id,
        user_id,
        LOWER(TRIM(city)) AS city_clean,
        DATE_ADD(order_timestamp_utc, INTERVAL 330 MINUTE) AS order_ts_ist,
        gmv,
        COALESCE(refund_amount, 0) AS refund_amount,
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
deduped AS (
    SELECT
        *,
        CASE WHEN HOUR(order_ts_ist) >= 22 OR HOUR(order_ts_ist) < 6 THEN 1 ELSE 0 END AS is_night
    FROM cleaned_orders
    WHERE rn = 1
      AND order_ts_ist >= '2026-09-28 00:00:00'
),
-- Core metrics (Q1, Q3, Q4, Q5, Q6, Q9) in ONE scan
core_metrics AS (
    SELECT
        COUNT(*) AS delivered_orders,
        ROUND(100.0 * AVG(is_night), 2) AS night_share_pct,
        ROUND(AVG(CASE WHEN is_night = 1 THEN gmv END), 2) AS night_aov,
        ROUND(AVG(CASE WHEN is_night = 0 THEN gmv END), 2) AS day_aov,
        ROUND(100.0 * AVG(CASE WHEN is_night = 1 THEN is_on_time END), 2) AS night_ontime_pct,
        ROUND(100.0 * AVG(CASE WHEN is_night = 0 THEN is_on_time END), 2) AS day_ontime_pct,
        ROUND(AVG(CASE WHEN is_night = 1 THEN cm_pre_pkg_store END), 2) AS night_cm,
        ROUND(AVG(CASE WHEN is_night = 0 THEN cm_pre_pkg_store END), 2) AS day_cm,
        ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN refund_amount ELSE 0 END)
              / NULLIF(SUM(CASE WHEN is_night = 1 THEN gmv ELSE 0 END), 0), 2) AS night_refund_pct,
        ROUND(100.0 * SUM(CASE WHEN is_night = 0 THEN refund_amount ELSE 0 END)
              / NULLIF(SUM(CASE WHEN is_night = 0 THEN gmv ELSE 0 END), 0), 2) AS day_refund_pct
    FROM deduped
),
-- Q2: Top Net GMV city
top_city AS (
    SELECT city_clean, ROUND(SUM(gmv - refund_amount), 2) AS net_gmv
    FROM deduped
    GROUP BY city_clean
    ORDER BY net_gmv DESC
    LIMIT 1
),
-- Q7: Lowest Night CM city
low_cm_city AS (
    SELECT city_clean, ROUND(AVG(cm_pre_pkg_store), 2) AS night_cm
    FROM deduped
    WHERE is_night = 1
    GROUP BY city_clean
    ORDER BY night_cm ASC
    LIMIT 1
),
-- Q8: Night repeat rate
night_repeat AS (
    SELECT ROUND(100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS repeat_pct
    FROM (
        SELECT user_id, COUNT(*) AS cnt
        FROM deduped
        WHERE is_night = 1
        GROUP BY user_id
    ) u
),
-- Q10 & Q11: Audit counts
audit AS (
    SELECT
        (SELECT COUNT(*) FROM cleaned_orders WHERE rn > 1) AS dups_removed,
        (SELECT COUNT(*) FROM raw_orders) AS raw_rows
),
-- Q12: Experiment lift + z-stat
exp_stats AS (
    SELECT variant, COUNT(*) AS n, AVG(night_orders) AS m, VARIANCE(night_orders) AS v
    FROM (
        SELECT e.user_id, e.variant, COUNT(d.order_id) AS night_orders
        FROM experiment_assignments e
        LEFT JOIN deduped d ON e.user_id = d.user_id AND d.is_night = 1
        GROUP BY e.user_id, e.variant
    ) x
    GROUP BY variant
),
exp_final AS (
    SELECT
        ROUND(100.0 * (MAX(CASE WHEN variant='free_delivery' THEN m END) - MAX(CASE WHEN variant='control' THEN m END))
              / NULLIF(MAX(CASE WHEN variant='control' THEN m END), 0), 2) AS lift_pct,
        ROUND((MAX(CASE WHEN variant='free_delivery' THEN m END) - MAX(CASE WHEN variant='control' THEN m END))
              / NULLIF(SQRT((MAX(CASE WHEN variant='free_delivery' THEN v END)/MAX(CASE WHEN variant='free_delivery' THEN n END))
                          + (MAX(CASE WHEN variant='control' THEN v END)/MAX(CASE WHEN variant='control' THEN n END))), 0), 2) AS z_stat
    FROM exp_stats
)

-- Final single summary table (same shape as summary_answers.csv)
SELECT 'Q1' AS q, 'Delivered orders (16w)' AS metric, FORMAT(delivered_orders, 0) AS value FROM core_metrics
UNION ALL
SELECT 'Q2', 'Top Net GMV city', CONCAT(city_clean, ' (', FORMAT(net_gmv, 2), ')') FROM top_city
UNION ALL
SELECT 'Q3', 'Night order share (%)', CONCAT(night_share_pct, '%') FROM core_metrics
UNION ALL
SELECT 'Q4', 'AOV Night / Day', CONCAT(night_aov, ' / ', day_aov) FROM core_metrics
UNION ALL
SELECT 'Q5', 'On-time % Night / Day', CONCAT(night_ontime_pct, '% / ', day_ontime_pct, '%') FROM core_metrics
UNION ALL
SELECT 'Q6', 'Pre-pkg/store CM Night / Day', CONCAT(night_cm, ' / ', day_cm) FROM core_metrics
UNION ALL
SELECT 'Q7', 'Lowest night CM city', CONCAT(city_clean, ' (', night_cm, ')') FROM low_cm_city
UNION ALL
SELECT 'Q8', 'Night repeat rate (%)', CONCAT(repeat_pct, '%') FROM night_repeat
UNION ALL
SELECT 'Q9', 'Refund rate % Night / Day', CONCAT(night_refund_pct, '% / ', day_refund_pct, '%') FROM core_metrics
UNION ALL
SELECT 'Q10', 'Duplicate order_id rows removed', FORMAT(dups_removed, 0) FROM audit
UNION ALL
SELECT 'Q11', 'Raw rows processed', FORMAT(raw_rows, 0) FROM audit
UNION ALL
SELECT 'Q12', 'Experiment lift (free_delivery vs control)', CONCAT(lift_pct, '% (z = ', z_stat, ')') FROM exp_final;