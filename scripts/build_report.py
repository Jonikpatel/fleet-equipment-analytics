"""Build the executive report as a multi-page PDF using matplotlib.

Every number in the text is computed from results/*.csv, so the report updates
if the data or queries change. Run scripts/run_analysis.py first.

Output: reports/executive_report.pdf
"""
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
R = lambda n: pd.read_csv(ROOT / "results" / f"{n}.csv")

kpi = R("exec_kpis").iloc[0]
dist = R("availability_by_district")
typ = R("availability_by_type")
age = R("age_vs_downtime")
conc = R("cost_concentration")
mix = R("preventive_vs_repair_mix")
cov = R("stock_coverage")
inv = R("inventory_overview").iloc[0]
spend = R("parts_spend_by_category")
cost_type = R("cost_per_unit_by_type")
outliers = R("high_cost_outliers").head(8)
dq = R("data_quality_summary").set_index("check")["problem_rows"]
dup_cost = R("dq_duplicate_cost_impact").iloc[0, 0]

NAVY, RED, GREY, BG = "#1F3864", "#B23A48", "#8A94A6", "#F2F5FA"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                    "font.family": "sans-serif", "figure.facecolor": "white"})

# ---- insights and recommendations, computed from the data ----
worst_d, best_d = dist.iloc[0], dist.iloc[-1]
worst_t, best_t = typ.iloc[0], typ.iloc[-1]
top10 = conc.loc[conc["decile"] == 1, "pct_of_total_cost"].iloc[0]
top20 = conc.loc[conc["decile"] <= 2, "pct_of_total_cost"].sum()
ratio = kpi["avg_repair_cost"] / kpi["avg_preventive_cost"]
old, new = age.iloc[0], age.iloc[-1]
age_gap = 100 * (old["avg_downtime_hrs_per_unit_month"] / new["avg_downtime_hrs_per_unit_month"] - 1)
heavy = mix[mix["equipment_type"].isin(["Motor Grader", "Dump Truck", "Loader"])]
n_risk = int(cov["at_risk"].sum())
top_spend = spend.iloc[0]
total_cost = kpi["total_cost"]

insights = [
    ("Availability varies across districts and equipment",
     f"Fleet availability is {kpi['fleet_availability_pct']}%. District {worst_d['district']} is lowest at {worst_d['availability_pct']}% and "
     f"{best_d['district']} highest at {best_d['availability_pct']}%, a {best_d['availability_pct'] - worst_d['availability_pct']:.1f}-point spread. "
     f"By type, {worst_t['equipment_type']} units are available {worst_t['availability_pct']}% of scheduled time versus {best_t['availability_pct']}% for {best_t['equipment_type']}."),
    ("A small share of units drives much of the cost",
     f"The highest-cost 10% of units account for {top10:.0f}% of maintenance cost, and the top 20% account for {top20:.0f}%. "
     f"These units are the best place to look first for replace-or-repair decisions."),
    ("Repairs cost far more than preventive work",
     f"An average repair work order costs ${kpi['avg_repair_cost']:,.0f} versus ${kpi['avg_preventive_cost']:,.0f} for preventive work, about {ratio:.1f} times as much. "
     f"Preventive work is {kpi['preventive_pct']}% of work orders overall, but only "
     f"{heavy['preventive_pct'].min():.0f}% to {heavy['preventive_pct'].max():.0f}% for graders, dump trucks, and loaders."),
    ("Older equipment is down more",
     f"Units from 2013 or earlier average {old['avg_downtime_hrs_per_unit_month']} downtime hours per month, about {age_gap:.0f}% more than "
     f"units from 2020 or newer ({new['avg_downtime_hrs_per_unit_month']})."),
    ("Some parts may run out before a resupply could arrive",
     f"{int(inv['parts_at_or_below_reorder'])} of {int(inv['parts'])} parts are at or below their reorder point, and {n_risk} have less stock on hand "
     f"than their supplier lead time would cover. By spend, {top_spend['category']} is the largest category at ${top_spend['parts_spend']:,.0f}."),
    ("Data quality problems are small but real",
     f"{int(dq['duplicate work orders'])} duplicated work orders inflate cost by about ${dup_cost:,.0f} ({100 * dup_cost / total_cost:.1f}% of total), "
     f"{int(dq['negative cost'])} records have negative costs, {int(dq['closed before opened'])} close before they open, and "
     f"{int(dq['missing district'])} units have no district. These are excluded or flagged in the queries so they do not distort the results."),
]

recs = [
    "Review the highest-cost units (see the outlier table, page 3) for replace-versus-repair decisions.",
    f"Look at why preventive work is lowest on {', '.join(heavy.sort_values('preventive_pct')['equipment_type'].head(2))}, and test whether more preventive work lowers repair cost and downtime.",
    f"Check reorder points for the {n_risk} at-risk parts against supplier lead times, starting with the shortest coverage.",
    "Fix duplicate and negative-cost entries at the source, and require a district on every equipment record.",
    "Track availability, cost per unit, preventive share, and parts coverage monthly in one executive dashboard.",
]

cards = [
    ("Fleet availability", f"{kpi['fleet_availability_pct']}%"),
    ("Units", f"{int(kpi['units']):,}"),
    ("Maintenance cost", f"${total_cost / 1e6:.2f}M"),
    ("Preventive share", f"{kpi['preventive_pct']}%"),
    ("Parts at risk", f"{n_risk} of {int(inv['parts'])}"),
]

PAGE_W, PAGE_H = 11.69, 8.27  # A4 landscape


def new_page():
    fig = plt.figure(figsize=(PAGE_W, PAGE_H))
    fig.text(0.05, 0.97, "Equipment Program Executive Report", fontsize=17, fontweight="bold",
             color=NAVY, ha="left", va="top")
    fig.text(0.95, 0.97, "Synthetic data", fontsize=9, color=GREY, ha="right", va="top")
    return fig


def section(fig, x, y, title):
    fig.text(x, y, title, fontsize=12, fontweight="bold", color=NAVY, ha="left", va="top")
    line = plt.Line2D([x, x + 0.30], [y - 0.025, y - 0.025], transform=fig.transFigure, color=NAVY, lw=1.5)
    fig.add_artist(line)


def wrap_text(fig, x, y, text, width_frac, fontsize=9, color="black", bold=False, gap_after=0.012):
    """Draw wrapped text at (x, y) in figure fractions; return the y position below it."""
    chars_per_line = max(10, int(width_frac * PAGE_W * 72 / (fontsize * 0.52)))
    wrapped = "\n".join(textwrap.wrap(text, chars_per_line) or [""])
    fig.text(x, y, wrapped, fontsize=fontsize, color=color, ha="left", va="top",
             fontweight="bold" if bold else "normal", linespacing=1.3)
    lines = wrapped.count("\n") + 1
    return y - lines * fontsize * 1.3 / 72 / PAGE_H - gap_after


def add_table(fig, x, y, w, h, df, headers, fontsize=8):
    ax = fig.add_axes([x, y, w, h])
    ax.axis("off")
    tbl = ax.table(cellText=df.values.tolist(), colLabels=headers, loc="upper left", cellLoc="left")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(fontsize)
    tbl.scale(1, 1.6)
    for j in range(len(headers)):
        tbl[0, j].set_facecolor("#E8EDF5")
        tbl[0, j].set_text_props(fontweight="bold", color=NAVY)
        for i in range(1, len(df) + 1):
            tbl[i, j].set_edgecolor("#D5DBE5")


pages = []

# ---------- Page 1: KPIs and key insights ----------
fig = new_page()
pages.append(fig)
fig.add_artist(plt.Rectangle((0.05, 0.885), 0.90, 0.035, transform=fig.transFigure,
                             facecolor="#FFF4D6", edgecolor="#E0C36A", lw=1))
fig.text(0.055, 0.902, "Synthetic data. All figures come from generated data, not from any real agency system; the purpose is to show the "
         "analysis method and reporting style.", fontsize=8, color="#5B4A1F", ha="left", va="center")

n = len(cards)
gap, card_w = 0.015, 0.175
for i, (label, value) in enumerate(cards):
    cx = 0.05 + i * (card_w + gap)
    fig.add_artist(plt.Rectangle((cx, 0.755), card_w, 0.095, transform=fig.transFigure,
                                 facecolor=BG, edgecolor="#D5DBE5", lw=0.8))
    fig.text(cx + card_w / 2, 0.832, value, fontsize=15, fontweight="bold", color=NAVY, ha="center", va="center")
    fig.text(cx + card_w / 2, 0.778, label, fontsize=8.5, color="#4A5568", ha="center", va="center")

section(fig, 0.05, 0.715, "Key insights")
y = 0.675
for i, (head, body) in enumerate(insights):
    y = wrap_text(fig, 0.05, y, f"{i + 1}. {head}", 0.90, fontsize=10, color=NAVY, bold=True, gap_after=0.004)
    y = wrap_text(fig, 0.075, y, body, 0.88, fontsize=9, gap_after=0.022)

# ---------- Page 2: availability and cost charts ----------
fig = new_page()
pages.append(fig)
section(fig, 0.05, 0.955, "Availability and cost patterns")

ax = fig.add_axes([0.05, 0.56, 0.42, 0.32])
ax.bar(dist["district"], dist["availability_pct"], color=NAVY)
ax.set_ylim(dist["availability_pct"].min() - 2, 100)
for x, v in zip(dist["district"], dist["availability_pct"]):
    ax.text(x, v + 0.2, f"{v:.1f}", ha="center", fontsize=8)
ax.set_title("Equipment availability by district", fontsize=10, color=NAVY)
ax.set_ylabel("Availability % (axis does not start at zero)")
ax.set_xticks(range(len(dist)))
ax.set_xticklabels(dist["district"], rotation=45, ha="right", fontsize=7.5)

ax = fig.add_axes([0.53, 0.56, 0.42, 0.32])
t = typ.sort_values("avg_downtime_hrs_per_unit_month")
ax.barh(t["equipment_type"], t["avg_downtime_hrs_per_unit_month"], color=NAVY)
ax.set_title("Average downtime hours per unit per month, by type", fontsize=10, color=NAVY)
ax.set_xlabel("Hours")

ax = fig.add_axes([0.05, 0.12, 0.42, 0.32])
m = R("monthly_downtime_trend")
ax.plot(m["month_start"], m["avg_downtime_hrs_per_unit"], color=NAVY, marker="o", ms=3)
ax.set_title("Average downtime per unit by month", fontsize=10, color=NAVY)
ax.set_ylabel("Hours")
ax.tick_params(axis="x", labelsize=7)
fig.autofmt_xdate()

ax = fig.add_axes([0.53, 0.12, 0.42, 0.32])
c = cost_type.sort_values("cost_per_unit")
ax.barh(c["equipment_type"], c["cost_per_unit"], color=NAVY)
ax.set_title("Maintenance cost per unit, by type", fontsize=10, color=NAVY)
ax.set_xlabel("Dollars")

# ---------- Page 3: concentration, mix, outliers, data quality ----------
fig = new_page()
pages.append(fig)
section(fig, 0.05, 0.955, "Cost concentration, maintenance mix, and data quality")

ax = fig.add_axes([0.05, 0.56, 0.42, 0.32])
ax.bar(conc["decile"].astype(str), conc["pct_of_total_cost"], color=[RED if d <= 2 else NAVY for d in conc["decile"]])
ax.set_title("Share of maintenance cost by unit decile (1 = highest-cost 10%)", fontsize=9.5, color=NAVY)
ax.set_xlabel("Unit decile")
ax.set_ylabel("% of total cost")

ax = fig.add_axes([0.53, 0.56, 0.42, 0.32])
mm = mix.sort_values("preventive_pct")
ax.barh(mm["equipment_type"], mm["preventive_pct"], color=NAVY)
ax.set_title("Preventive work orders, % of all work orders, by type", fontsize=9.5, color=NAVY)
ax.set_xlabel("%")

fig.text(0.05, 0.505, "Highest-cost units (top of each equipment type's cost range)", fontsize=10, fontweight="bold", color=NAVY)
out_cols = ["equipment_id", "equipment_type", "district", "model_year", "work_orders", "total_cost"]
out_heads = ["Unit", "Type", "District", "Model year", "Work orders", "Total cost ($)"]
add_table(fig, 0.05, 0.03, 0.44, 0.44, outliers[out_cols], out_heads)

fig.text(0.53, 0.505, "Data quality checks", fontsize=10, fontweight="bold", color=NAVY)
dq_df = R("data_quality_summary")
add_table(fig, 0.53, 0.03, 0.42, 0.44, dq_df, ["Check", "Rows flagged"])

# ---------- Page 4: parts, actions, method ----------
fig = new_page()
pages.append(fig)
section(fig, 0.05, 0.955, "Parts inventory, recommended actions, and method")

ax = fig.add_axes([0.05, 0.50, 0.42, 0.38])
risk = cov[cov["at_risk"] == 1].head(10).iloc[::-1]
ypos = range(len(risk))
ax.barh([i + 0.2 for i in ypos], risk["months_of_coverage"], height=0.4, color=RED, label="Months of stock on hand")
ax.barh([i - 0.2 for i in ypos], risk["lead_time_months"], height=0.4, color=GREY, label="Supplier lead time (months)")
ax.set_yticks(list(ypos))
ax.set_yticklabels(risk["part_id"] + "  " + risk["category"].str.split(" and ").str[0], fontsize=7.5)
ax.legend(frameon=False, fontsize=8, loc="lower right")
ax.set_title("At-risk parts: stock coverage vs. supplier lead time", fontsize=10, color=NAVY)

ax = fig.add_axes([0.53, 0.50, 0.42, 0.38])
sp2 = spend.sort_values("parts_spend")
ax.barh(sp2["category"], sp2["parts_spend"], color=NAVY)
ax.set_title("Parts spend by category", fontsize=10, color=NAVY)
ax.set_xlabel("Dollars")

fig.text(0.05, 0.44, "Recommended actions to investigate", fontsize=11, fontweight="bold", color=NAVY)
y = 0.41
for i, r in enumerate(recs):
    y = wrap_text(fig, 0.05, y, f"{i + 1}. {r}", 0.40, fontsize=8.5, gap_after=0.008)

fig.text(0.53, 0.44, "Method and limits", fontsize=11, fontweight="bold", color=NAVY)
method = ("SQL queries in sql/ run against five CSV tables. Negative costs are excluded from cost measures, units without a district are "
          "excluded from district views, and open work orders are excluded from time averages. The latest year of work orders is partial. "
          "Because the data is synthetic, the patterns reflect how it was generated, and the recommendations are examples of the kind of "
          "follow-up an analyst would raise with the program, not conclusions about real equipment.")
wrap_text(fig, 0.53, 0.41, method, 0.42, fontsize=8.5)

out_pdf = ROOT / "reports" / "executive_report.pdf"
with PdfPages(out_pdf) as pdf:
    for f in pages:
        pdf.savefig(f)
        plt.close(f)

print("report written:", out_pdf.relative_to(ROOT))
for h, t in insights:
    print("-", h, ":", t)
