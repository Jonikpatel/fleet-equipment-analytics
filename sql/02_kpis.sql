-- KPI queries. Standard SQL that runs in BigQuery and DuckDB.
-- Each query starts with a "-- name:" line used by scripts/run_analysis.py.

-- name: availability_by_district
SELECT e.district,
       COUNT(DISTINCT e.equipment_id)                                  AS units,
       ROUND(SUM(s.downtime_hours), 0)                                 AS downtime_hours,
       ROUND(100 * (1 - SUM(s.downtime_hours) / SUM(s.scheduled_hours)), 1) AS availability_pct
FROM status_log s
JOIN equipment e ON s.equipment_id = e.equipment_id
WHERE e.district IS NOT NULL
GROUP BY e.district
ORDER BY availability_pct;

-- name: availability_by_type
SELECT e.equipment_type,
       COUNT(DISTINCT e.equipment_id)                                  AS units,
       ROUND(AVG(s.downtime_hours), 1)                                 AS avg_downtime_hrs_per_unit_month,
       ROUND(100 * (1 - SUM(s.downtime_hours) / SUM(s.scheduled_hours)), 1) AS availability_pct
FROM status_log s
JOIN equipment e ON s.equipment_id = e.equipment_id
GROUP BY e.equipment_type
ORDER BY availability_pct;

-- name: monthly_downtime_trend
SELECT s.month_start,
       ROUND(AVG(s.downtime_hours), 1) AS avg_downtime_hrs_per_unit
FROM status_log s
GROUP BY s.month_start
ORDER BY s.month_start;

-- name: age_vs_downtime
SELECT CASE WHEN e.model_year >= 2020 THEN '2020 or newer'
            WHEN e.model_year >= 2014 THEN '2014-2019'
            ELSE '2013 or older' END                AS age_band,
       COUNT(DISTINCT e.equipment_id)               AS units,
       ROUND(AVG(s.downtime_hours), 1)              AS avg_downtime_hrs_per_unit_month
FROM status_log s
JOIN equipment e ON s.equipment_id = e.equipment_id
GROUP BY age_band
ORDER BY age_band;

-- name: cost_per_unit_by_type
-- Excludes negative costs (see data quality checks).
SELECT e.equipment_type,
       COUNT(DISTINCT e.equipment_id)                      AS units,
       ROUND(SUM(w.cost), 0)                               AS total_cost,
       ROUND(SUM(w.cost) / COUNT(DISTINCT e.equipment_id), 0) AS cost_per_unit
FROM equipment e
LEFT JOIN work_orders w
       ON e.equipment_id = w.equipment_id AND w.cost > 0
GROUP BY e.equipment_type
ORDER BY cost_per_unit DESC;

-- name: preventive_vs_repair_mix
SELECT e.equipment_type,
       COUNT(*)                                                         AS work_orders,
       ROUND(100.0 * SUM(CASE WHEN w.wo_type = 'Preventive' THEN 1 ELSE 0 END) / COUNT(*), 1) AS preventive_pct,
       ROUND(AVG(CASE WHEN w.wo_type = 'Preventive' THEN w.cost END), 0) AS avg_preventive_cost,
       ROUND(AVG(CASE WHEN w.wo_type = 'Repair'     THEN w.cost END), 0) AS avg_repair_cost
FROM work_orders w
JOIN equipment e ON w.equipment_id = e.equipment_id
WHERE w.cost > 0
GROUP BY e.equipment_type
ORDER BY preventive_pct;

-- name: high_cost_outliers
-- Units whose total cost is in the top 5% of their own equipment type.
WITH unit_cost AS (
  SELECT e.equipment_id, e.equipment_type, e.district, e.model_year,
         COUNT(*)           AS work_orders,
         ROUND(SUM(w.cost), 0) AS total_cost
  FROM work_orders w
  JOIN equipment e ON w.equipment_id = e.equipment_id
  WHERE w.cost > 0
  GROUP BY e.equipment_id, e.equipment_type, e.district, e.model_year
),
ranked AS (
  SELECT *,
         PERCENT_RANK() OVER (PARTITION BY equipment_type ORDER BY total_cost) AS pct_rank
  FROM unit_cost
)
SELECT equipment_id, equipment_type, district, model_year, work_orders, total_cost
FROM ranked
WHERE pct_rank >= 0.95
ORDER BY total_cost DESC
LIMIT 15;

-- name: repeat_repairs
-- Units with 5 or more repair work orders in 2025.
SELECT w.equipment_id, e.equipment_type, e.district,
       COUNT(*) AS repair_work_orders_2025
FROM work_orders w
JOIN equipment e ON w.equipment_id = e.equipment_id
WHERE w.wo_type = 'Repair'
  AND EXTRACT(YEAR FROM w.opened_date) = 2025
GROUP BY w.equipment_id, e.equipment_type, e.district
HAVING COUNT(*) >= 5
ORDER BY repair_work_orders_2025 DESC, w.equipment_id
LIMIT 15;
