"""Run the SQL files against the CSVs with DuckDB, save results and charts."""
import re
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
con = duckdb.connect()
for t in ("equipment", "work_orders", "status_log", "parts", "part_usage"):
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_csv_auto('{ROOT / 'data' / (t + '.csv')}')")


def run_file(path):
    text = path.read_text()
    out = {}
    for block in re.split(r"(?m)^-- name:\s*", text)[1:]:
        name, _, sql = block.partition("\n")
        out[name.strip()] = con.execute(sql).df()
    return out


results = {}
for f in ("02_kpis.sql", "03_data_quality.sql", "04_inventory.sql", "05_executive_kpis.sql"):
    results.update(run_file(ROOT / "sql" / f))

for name, df in results.items():
    df.to_csv(ROOT / "results" / f"{name}.csv", index=False)

# data quality summary
dq = [(n.replace("dq_", "").replace("_", " "), int(d.iloc[0, 0])) for n, d in results.items() if n.startswith("dq_") and "problem_rows" in d.columns]
with open(ROOT / "results" / "data_quality_summary.csv", "w") as fh:
    fh.write("check,problem_rows\n")
    for c, n in dq:
        fh.write(f"{c},{n}\n")

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
NAVY = "#1F3864"

d = results["availability_by_district"]
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar(d["district"], d["availability_pct"], color=NAVY)
ax.set_ylim(d["availability_pct"].min() - 2, 100)
for x, v in zip(d["district"], d["availability_pct"]):
    ax.text(x, v + 0.2, f"{v:.1f}", ha="center", fontsize=8)
ax.set_title("Equipment availability by district (synthetic data; axis does not start at zero)")
ax.set_ylabel("Availability %")
fig.tight_layout(); fig.savefig(ROOT / "charts" / "availability_by_district.png", dpi=150); plt.close(fig)

t = results["availability_by_type"].sort_values("avg_downtime_hrs_per_unit_month")
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(t["equipment_type"], t["avg_downtime_hrs_per_unit_month"], color=NAVY)
ax.set_title("Average downtime hours per unit per month, by type (synthetic data)")
ax.set_xlabel("Hours")
fig.tight_layout(); fig.savefig(ROOT / "charts" / "downtime_by_type.png", dpi=150); plt.close(fig)

m = results["monthly_downtime_trend"]
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(m["month_start"], m["avg_downtime_hrs_per_unit"], color=NAVY, marker="o", ms=3)
ax.set_title("Average downtime per unit by month (synthetic data)")
ax.set_ylabel("Hours")
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(ROOT / "charts" / "monthly_trend.png", dpi=150); plt.close(fig)

c = results["cost_per_unit_by_type"].sort_values("cost_per_unit")
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(c["equipment_type"], c["cost_per_unit"], color=NAVY)
ax.set_title("Maintenance cost per unit, by type (synthetic data)")
ax.set_xlabel("Dollars")
fig.tight_layout(); fig.savefig(ROOT / "charts" / "cost_per_unit_by_type.png", dpi=150); plt.close(fig)

print("done")
for k in ("availability_by_district", "availability_by_type", "age_vs_downtime", "cost_per_unit_by_type", "preventive_vs_repair_mix", "high_cost_outliers", "repeat_repairs"):
    print("\n==", k); print(results[k].head(12).to_string(index=False))
print("\n== data quality"); print(dq)
