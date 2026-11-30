"""Independent re-calculation of the dashboard's headline measures in Python (pandas).

This is the test oracle: it re-implements the DAX logic from first principles so the
numbers shown in Power BI (and in the browser demo) can be checked against the CSV files.

    python scripts/reference_measures.py                  # all portfolios, latest month
    python scripts/reference_measures.py --portfolio "Digital Services" --month 2026-03
    python scripts/reference_measures.py --write          # refresh docs/sample-results/expected_values.json
"""
from __future__ import annotations

import argparse
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ACTIVE_STAGES = {"Initiation", "Planning", "Execution"}


def load(data: Path = DATA) -> dict[str, pd.DataFrame]:
    t = {f.stem: pd.read_csv(f) for f in data.glob("*.csv")}
    t["dim_project"] = (t["dim_project"]
                        .merge(t["dim_program"], on="program_key")
                        .merge(t["dim_portfolio"], on="portfolio_key"))
    return t


def _div(a, b):
    return None if not b else a / b


# Rounding and status policy, shared with the browser demo (docs/demo/demo.js) and documented in docs/dax_measures.md.
# Ratios are rounded to 2 decimals, half away from zero, before they are labelled, so a displayed 1.00 is never
# described as behind schedule or over budget. Blank or non-finite values (division by zero) are "not available".
def round2(v):
    if v is None or not math.isfinite(v):
        return None
    return float(Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _status(above: str, equal: str, below: str):
    def label(v):
        x = round2(v)
        if x is None:
            return "not available"
        return above if x > 1 else equal if x == 1 else below
    return label


STATUS = {
    "CPI": _status("under budget", "on budget", "over budget"),
    "SPI": _status("ahead of schedule", "on schedule", "behind schedule"),
}


def compute(t: dict[str, pd.DataFrame], portfolio: str | None = None, month: str | None = None) -> dict[str, float | int | None]:
    """Headline card values for a Portfolio slicer value and a Month slicer value (year_month, e.g. '2026-03')."""
    d = t["dim_date"]
    max_date = d.loc[d.year_month == month, "date"].iloc[0] if month else d["date"].max()
    p = t["dim_project"]
    if portfolio:
        p = p[p.portfolio_name == portfolio]
    keys = set(p.project_key)

    snap = t["fact_project_snapshot"]
    snap = snap[snap.project_key.isin(keys) & (snap.snapshot_date <= max_date)]
    last = snap.sort_values("snapshot_date").groupby("project_key").tail(1).set_index("project_key")
    pv, ev, ac = last.planned_value.sum(), last.earned_value.sum(), last.actual_cost.sum()
    bac = p.budget_at_completion.sum()
    cpi_by = last.earned_value / last.actual_cost
    eac = sum(row.budget_at_completion / cpi_by[row.project_key]
              if row.project_key in cpi_by.index and cpi_by[row.project_key] else row.budget_at_completion
              for row in p.itertuples())
    rag = last.overall_rag.value_counts()
    red, amber, green = (int(rag.get(k, 0)) for k in ("Red", "Amber", "Green"))

    bud = t["fact_budget"]
    bud = bud[bud.project_key.isin(keys)]
    if month:
        bud = bud[bud.month_end == max_date]
    b_amt, a_amt = bud.budget_amount.sum(), bud.actual_amount.sum()

    ms = t["fact_milestone"]
    ms = ms[ms.project_key.isin(keys)]
    due = ms[(ms.planned_date <= max_date) & (ms.status != "Cancelled")]
    on_time = ms[(ms.status == "Complete") & (ms.slip_days <= 7) & (ms.planned_date <= max_date)]
    done = ms[ms.status == "Complete"]

    rk = t["fact_risk"]
    rk = rk[rk.project_key.isin(keys) & (rk.status != "Closed")]
    ra = t["fact_resource_allocation"]
    ra = ra[ra.project_key.isin(keys)]

    cpi, spi = _div(ev, ac), _div(ev, pv)
    return {
        "as_of": max_date,
        "Active Projects": int(p.lifecycle_stage.isin(ACTIVE_STAGES).sum()),
        "Budget at Completion": round(float(bac), 2),
        "Earned Value": round(float(ev), 2),
        "Actual Cost": round(float(ac), 2),
        "Planned Value": round(float(pv), 2),
        "CPI": None if cpi is None else round(cpi, 4),
        "SPI": None if spi is None else round(spi, 4),
        "Estimate at Completion": round(float(eac), 2),
        "Variance at Completion": round(float(bac - eac), 2),
        "Projects Red": red, "Projects Amber": amber, "Projects Green": green,
        "% Projects Red": None if not (red + amber + green) else round(red / (red + amber + green), 4),
        "Budget Amount": round(float(b_amt), 2),
        "Actual Spend": round(float(a_amt), 2),
        "Budget Variance %": None if not b_amt else round((b_amt - a_amt) / b_amt, 4),
        "Milestones Due": len(due),
        "Milestones On Time": len(on_time),
        "Milestone On-Time %": None if not len(due) else round(len(on_time) / len(due), 4),
        "Average Slip (days)": None if done.empty else round(float(done.slip_days.mean()), 2),
        "Open Risks": len(rk),
        "High Risks": int((rk.risk_score >= 15).sum()),
        "Risk Exposure": int(rk.risk_score.sum()),
        "Planned FTE": round(float(ra.planned_fte.sum()), 2),
        "Utilization %": None if not ra.planned_fte.sum() else round(float(ra.actual_fte.sum() / ra.planned_fte.sum()), 4),
    }


SCENARIOS = [
    {"label": "All portfolios, latest month (report default)", "portfolio": None, "month": None},
    {"label": "Digital Services, latest month", "portfolio": "Digital Services", "month": None},
    {"label": "All portfolios, as of March 2026", "portfolio": None, "month": "2026-03"},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--portfolio")
    ap.add_argument("--month")
    ap.add_argument("--write", action="store_true", help="write docs/sample-results/expected_values.json")
    a = ap.parse_args()
    t = load()
    if a.write:
        out = [{**s, "values": compute(t, s["portfolio"], s["month"])} for s in SCENARIOS]
        path = ROOT / "docs" / "sample-results" / "expected_values.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {path.relative_to(ROOT)}")
    for k, v in compute(t, a.portfolio, a.month).items():
        print(f"{k:24} {v}")


if __name__ == "__main__":
    main()
