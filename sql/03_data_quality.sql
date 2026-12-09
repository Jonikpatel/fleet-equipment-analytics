-- Data quality checks. Each returns the number of rows with a problem.
-- A real report should not go out until these are explained.

-- name: dq_missing_district
SELECT COUNT(*) AS problem_rows
FROM equipment
WHERE district IS NULL;

-- name: dq_duplicate_work_orders
-- Same equipment, open date, type and cost under different work order IDs.
SELECT COUNT(*) AS problem_rows
FROM (
  SELECT equipment_id, opened_date, wo_type, cost
  FROM work_orders
  GROUP BY equipment_id, opened_date, wo_type, cost
  HAVING COUNT(*) > 1
);

-- name: dq_negative_cost
SELECT COUNT(*) AS problem_rows
FROM work_orders
WHERE cost < 0;

-- name: dq_closed_before_opened
SELECT COUNT(*) AS problem_rows
FROM work_orders
WHERE closed_date < opened_date;

-- name: dq_open_work_orders
-- Not an error by itself, but averages that use close dates must exclude these.
SELECT COUNT(*) AS problem_rows
FROM work_orders
WHERE closed_date IS NULL;

-- name: dq_work_orders_without_equipment
SELECT COUNT(*) AS problem_rows
FROM work_orders w
LEFT JOIN equipment e ON w.equipment_id = e.equipment_id
WHERE e.equipment_id IS NULL;

-- name: dq_downtime_exceeds_scheduled
SELECT COUNT(*) AS problem_rows
FROM status_log
WHERE downtime_hours > scheduled_hours;
