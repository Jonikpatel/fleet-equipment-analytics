"""Generate SYNTHETIC fleet equipment data for practice analytics.

This is made-up data. It is not from, and does not represent, any real
agency system. A few data quality problems are injected on purpose so the
checks in sql/03_data_quality.sql have something to find.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

DISTRICTS = [f"D{n:02d}" for n in range(1, 13)]
TYPES = {
    # type: (count weight, mean downtime hrs/month, mean repair cost, planned share)
    "Dump Truck": (0.25, 38, 1800, 0.45),
    "Snow Plow": (0.15, 30, 2100, 0.40),
    "Loader": (0.10, 34, 2500, 0.45),
    "Motor Grader": (0.06, 40, 3200, 0.40),
    "Backhoe": (0.08, 28, 1500, 0.50),
    "Mower Tractor": (0.12, 22, 900, 0.55),
    "Pickup Truck": (0.24, 14, 500, 0.65),
}

N_EQUIP = 600
types = rng.choice(list(TYPES), size=N_EQUIP, p=[v[0] for v in TYPES.values()])
equipment = pd.DataFrame({
    "equipment_id": [f"EQ{n:04d}" for n in range(1, N_EQUIP + 1)],
    "district": rng.choice(DISTRICTS, size=N_EQUIP),
    "equipment_type": types,
    "model_year": rng.integers(2008, 2025, size=N_EQUIP),
})

# older equipment breaks down more
age = 2026 - equipment["model_year"]
age_factor = 1 + (age - age.mean()) / 40

months = pd.date_range("2024-01-01", "2026-09-01", freq="MS")

# --- status_log: one row per equipment per month ---------------------------
rows = []
for i, e in equipment.iterrows():
    base = TYPES[e["equipment_type"]][1] * age_factor[i]
    for m in months:
        seasonal = 1.25 if (e["equipment_type"] == "Snow Plow" and m.month in (12, 1, 2)) else 1.0
        down = max(0, rng.gamma(2.0, base * seasonal / 2.0))
        sched = 22 * 8  # scheduled hours in a month
        rows.append((e["equipment_id"], m.date(), sched, round(min(down, sched), 1)))
status_log = pd.DataFrame(rows, columns=["equipment_id", "month_start", "scheduled_hours", "downtime_hours"])

# --- work_orders -------------------------------------------------------------
wo_rows = []
wo_id = 1
for i, e in equipment.iterrows():
    mean_cost, planned = TYPES[e["equipment_type"]][2], TYPES[e["equipment_type"]][3]
    n = rng.poisson(5 * age_factor[i])
    for _ in range(n):
        opened = pd.Timestamp("2024-01-01") + pd.to_timedelta(int(rng.integers(0, 990)), unit="D")
        is_planned = rng.random() < planned
        cost = rng.gamma(2.0, (mean_cost * (0.5 if is_planned else 1.4)) / 2.0)
        hours = max(0.5, rng.gamma(2.0, (2.5 if is_planned else 7.0) / 2.0))
        closed = opened + pd.to_timedelta(int(np.ceil(hours / 6)) + int(rng.integers(0, 4)), unit="D")
        wo_rows.append((f"WO{wo_id:06d}", e["equipment_id"], opened.date(), closed.date(),
                        "Preventive" if is_planned else "Repair", round(cost, 2), round(hours, 1)))
        wo_id += 1
work_orders = pd.DataFrame(wo_rows, columns=[
    "wo_id", "equipment_id", "opened_date", "closed_date", "wo_type", "cost", "labor_hours"])

# --- inject known data quality issues (documented in the README) ------------
equipment.loc[rng.choice(equipment.index, 6, replace=False), "district"] = None
dupes = work_orders.sample(15, random_state=7).copy()
dupes["wo_id"] = [f"WO{wo_id + k:06d}" for k in range(len(dupes))]
work_orders = pd.concat([work_orders, dupes], ignore_index=True)
work_orders.loc[work_orders.sample(8, random_state=3).index, "cost"] *= -1
swap = work_orders.sample(10, random_state=5).index
work_orders.loc[swap, ["opened_date", "closed_date"]] = work_orders.loc[swap, ["closed_date", "opened_date"]].values
work_orders.loc[work_orders.sample(12, random_state=9).index, "closed_date"] = None  # still open

equipment.to_csv("data/equipment.csv", index=False)
work_orders.to_csv("data/work_orders.csv", index=False)
status_log.to_csv("data/status_log.csv", index=False)
print(len(equipment), "equipment,", len(work_orders), "work orders,", len(status_log), "status rows")

# --- parts inventory (added later; uses its own random stream so the data above is unchanged) ---
rng2 = np.random.default_rng(11)
CATS = {  # category: (n parts, unit cost range, usage weight repair, usage weight preventive)
    "Filters": (8, (12, 90), 0.5, 3.0),
    "Fluids and Lubricants": (6, (20, 140), 0.6, 2.5),
    "Brakes": (6, (60, 420), 1.2, 0.5),
    "Hydraulics": (7, (80, 900), 1.6, 0.3),
    "Tires": (4, (250, 1100), 0.8, 0.1),
    "Electrical": (6, (25, 380), 1.0, 0.2),
    "Engine and Drivetrain": (5, (150, 2400), 1.1, 0.2),
    "Cutting Edges and Blades": (4, (90, 650), 0.7, 0.3),
}
parts = []
pid = 1
for cat, (n, (lo, hi), _, _) in CATS.items():
    for _ in range(n):
        parts.append((f"P{pid:03d}", cat, round(float(rng2.uniform(lo, hi)), 2), int(rng2.integers(7, 61))))
        pid += 1
parts = pd.DataFrame(parts, columns=["part_id", "category", "unit_cost", "lead_time_days"])

usage = []
cat_of = parts.set_index("part_id")["category"].to_dict()
for _, w in work_orders.iterrows():
    k = rng2.poisson(2.2 if w["wo_type"] == "Repair" else 1.6)
    if k == 0:
        continue
    col = 2 if w["wo_type"] == "Repair" else 3
    wts = np.array([list(CATS.values())[list(CATS).index(cat_of[p])][col] for p in parts["part_id"]])
    wts = wts / wts.sum()
    for p in rng2.choice(parts["part_id"], size=k, p=wts):
        usage.append((w["wo_id"], p, int(rng2.integers(1, 4))))
part_usage = pd.DataFrame(usage, columns=["wo_id", "part_id", "quantity"])

avg_monthly = part_usage.groupby("part_id")["quantity"].sum() / 33
parts["reorder_point"] = [max(2, int(np.ceil(avg_monthly.get(p, 1) * 1.5))) for p in parts["part_id"]]
parts["on_hand"] = [int(rng2.uniform(0.3, 2.6) * r) for r in parts["reorder_point"]]
parts.to_csv("data/parts.csv", index=False)
part_usage.to_csv("data/part_usage.csv", index=False)
print(len(parts), "parts,", len(part_usage), "part usage rows")
