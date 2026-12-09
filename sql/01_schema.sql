-- BigQuery DDL for the synthetic fleet equipment tables.
-- Replace `your_project.fleet_demo` with your own project and dataset.

CREATE TABLE IF NOT EXISTS `your_project.fleet_demo.equipment` (
  equipment_id   STRING NOT NULL,
  district       STRING,
  equipment_type STRING,
  model_year     INT64
);

CREATE TABLE IF NOT EXISTS `your_project.fleet_demo.work_orders` (
  wo_id        STRING NOT NULL,
  equipment_id STRING NOT NULL,
  opened_date  DATE,
  closed_date  DATE,
  wo_type      STRING,   -- 'Preventive' or 'Repair'
  cost         NUMERIC,
  labor_hours  FLOAT64
);

CREATE TABLE IF NOT EXISTS `your_project.fleet_demo.status_log` (
  equipment_id    STRING NOT NULL,
  month_start     DATE,
  scheduled_hours FLOAT64,
  downtime_hours  FLOAT64
);

CREATE TABLE IF NOT EXISTS `your_project.fleet_demo.parts` (
  part_id        STRING NOT NULL,
  category       STRING,
  unit_cost      NUMERIC,
  lead_time_days INT64,
  reorder_point  INT64,
  on_hand        INT64
);

CREATE TABLE IF NOT EXISTS `your_project.fleet_demo.part_usage` (
  wo_id    STRING NOT NULL,
  part_id  STRING NOT NULL,
  quantity INT64
);
