-- Executive summary measures. Standard SQL (BigQuery and DuckDB).

-- name: exec_kpis
SELECT (SELECT ROUND(100 * (1 - SUM(downtime_hours) / SUM(scheduled_hours)), 1) FROM status_log) AS fleet_availability_pct,
       (SELECT COUNT(*) FROM equipment)                                                      AS units,
       COUNT(*)                                                                              AS work_orders,
       ROUND(SUM(cost), 0)                                                                   AS total_cost,
       ROUND(100.0 * SUM(CASE WHEN wo_type = 'Preventive' THEN 1 ELSE 0 END) / COUNT(*), 1) AS preventive_pct,
       ROUND(AVG(CASE WHEN wo_type = 'Preventive' THEN cost END), 0)                         AS avg_preventive_cost,
       ROUND(AVG(CASE WHEN wo_type = 'Repair' THEN cost END), 0)                             AS avg_repair_cost
FROM work_orders
WHERE cost > 0;

-- name: annual_cost_trend
-- The latest year is a partial year.
SELECT EXTRACT(YEAR FROM opened_date)                                    AS yr,
       COUNT(*)                                                          AS work_orders,
       ROUND(SUM(cost), 0)                                               AS total_cost,
       ROUND(100.0 * SUM(CASE WHEN wo_type = 'Preventive' THEN 1 ELSE 0 END) / COUNT(*), 1) AS preventive_pct
FROM work_orders
WHERE cost > 0
GROUP BY yr
ORDER BY yr;

-- name: cost_concentration
-- Share of total cost by decile of units, highest-cost decile first.
WITH unit_cost AS (
  SELECT equipment_id, SUM(cost) AS total_cost
  FROM work_orders
  WHERE cost > 0
  GROUP BY equipment_id
),
deciles AS (
  SELECT total_cost, NTILE(10) OVER (ORDER BY total_cost DESC) AS decile
  FROM unit_cost
)
SELECT decile,
       COUNT(*)                                                   AS units,
       ROUND(SUM(total_cost), 0)                                  AS cost,
       ROUND(100.0 * SUM(total_cost) / (SELECT SUM(total_cost) FROM unit_cost), 1) AS pct_of_total_cost
FROM deciles
GROUP BY decile
ORDER BY decile;

-- name: dq_duplicate_cost_impact
-- Dollar value of the extra copies of duplicated work orders.
SELECT ROUND(SUM((copies - 1) * cost), 0) AS inflated_cost
FROM (
  SELECT cost, COUNT(*) AS copies
  FROM work_orders
  WHERE cost > 0
  GROUP BY equipment_id, opened_date, wo_type, cost
  HAVING COUNT(*) > 1
);
