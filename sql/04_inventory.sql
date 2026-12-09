-- Parts inventory analysis. Standard SQL (BigQuery and DuckDB).

-- name: inventory_overview
SELECT COUNT(*)                                   AS parts,
       SUM(on_hand * unit_cost)                   AS inventory_value,
       SUM(CASE WHEN on_hand <= reorder_point THEN 1 ELSE 0 END) AS parts_at_or_below_reorder
FROM parts;

-- name: stock_coverage
-- Months of coverage = on hand / average monthly usage.
-- A part is "at risk" when coverage is shorter than its supplier lead time.
WITH months AS (
  SELECT COUNT(DISTINCT EXTRACT(YEAR FROM opened_date) * 100 + EXTRACT(MONTH FROM opened_date)) AS n
  FROM work_orders
),
usage AS (
  SELECT u.part_id, SUM(u.quantity) AS total_qty
  FROM part_usage u
  GROUP BY u.part_id
)
SELECT p.part_id, p.category, p.on_hand, p.reorder_point, p.lead_time_days,
       ROUND(us.total_qty * 1.0 / m.n, 1)                       AS avg_monthly_usage,
       ROUND(p.on_hand / (us.total_qty * 1.0 / m.n), 1)         AS months_of_coverage,
       ROUND(p.lead_time_days / 30.0, 1)                        AS lead_time_months,
       CASE WHEN p.on_hand / (us.total_qty * 1.0 / m.n) < p.lead_time_days / 30.0
            THEN 1 ELSE 0 END                                   AS at_risk
FROM parts p
JOIN usage us ON p.part_id = us.part_id
CROSS JOIN months m
ORDER BY at_risk DESC, months_of_coverage;

-- name: parts_spend_by_category
SELECT p.category,
       SUM(u.quantity)                      AS units_used,
       ROUND(SUM(u.quantity * p.unit_cost), 0) AS parts_spend
FROM part_usage u
JOIN parts p ON u.part_id = p.part_id
GROUP BY p.category
ORDER BY parts_spend DESC;

-- name: top_parts_by_spend
SELECT p.part_id, p.category, SUM(u.quantity) AS units_used,
       ROUND(SUM(u.quantity * p.unit_cost), 0) AS parts_spend
FROM part_usage u
JOIN parts p ON u.part_id = p.part_id
GROUP BY p.part_id, p.category
ORDER BY parts_spend DESC
LIMIT 10;
