"""Generate the synthetic dataset for the Enterprise Project Portfolio Management Dashboard.

Fictional organization, fully synthetic data, fixed seed. Writes star-schema CSV files to data/.
Earned value logic: planned value (PV) follows an S-curve over the planned schedule, earned value
(EV) = budget at completion x percent complete, actual cost (AC) = EV / CPI with per-project drift.
"""
from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20261201
AS_OF = date(2026, 10, 31)
FIRST_MONTH = date(2025, 1, 1)
OUT = Path(__file__).resolve().parents[1] / "data"
rng = random.Random(SEED)

PORTFOLIOS = {
    "Digital Services": ["Client Self-Service", "Digital Channels"],
    "Data & Analytics": ["Enterprise Data Platform", "Reporting Modernization"],
    "Operations Excellence": ["Process Automation", "Workplace Modernization"],
    "Risk & Compliance": ["Regulatory Change", "Security Uplift"],
    "Infrastructure": ["Cloud Migration", "Network Refresh"],
}
OBJECTIVES = ["Improve client experience", "Reduce operating cost", "Strengthen compliance", "Enable data-driven decisions", "Modernize technology"]
DEPARTMENTS = ["Finance", "Operations", "Client Services", "Technology", "Risk", "Human Resources"]
METHODS = ["Agile", "Waterfall", "Hybrid"]
FIRST = ["Avery", "Jordan", "Morgan", "Riley", "Casey", "Taylor", "Quinn", "Parker", "Rowan", "Emerson", "Hayden", "Sasha"]
LAST = ["Tremblay", "Singh", "Chen", "Okafor", "Martin", "Nguyen", "Roy", "Silva", "Kowalski", "Haddad", "Clarke", "Fortin"]
WORDS_A = ["Unified", "Smart", "Secure", "Integrated", "Next-Gen", "Automated", "Connected", "Modern"]
WORDS_B = ["Onboarding", "Payments", "Data Hub", "Case Management", "Reporting", "Identity", "Scheduling", "Document Portal", "Service Desk", "Forecasting"]
ROLES = ["Project Manager", "Business Analyst", "Developer", "Data Engineer", "Tester", "Architect", "Change Manager"]
RISK_CATS = ["Schedule", "Budget", "Resourcing", "Technical", "Vendor", "Regulatory", "Adoption"]


def month_starts(a: date, b: date):
    d = date(a.year, a.month, 1)
    while d <= b:
        yield d
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def month_end(d: date) -> date:
    n = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return n - timedelta(days=1)


def s_curve(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 / (1 + math.exp(-10 * (x - 0.5))) if 0 < x < 1 else x


def write(name: str, rows: list[dict]):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    people = [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(30)]
    managers = sorted(set(people))[:12]
    sponsors = sorted(set(people))[12:20]

    dim_portfolio, dim_program = [], []
    for i, (pf, progs) in enumerate(PORTFOLIOS.items(), 1):
        dim_portfolio.append({"portfolio_key": i, "portfolio_name": pf, "portfolio_owner": sponsors[i % len(sponsors)]})
        for p in progs:
            dim_program.append({"program_key": len(dim_program) + 1, "program_name": p, "portfolio_key": i})
    dim_department = [{"department_key": i, "department_name": d} for i, d in enumerate(DEPARTMENTS, 1)]

    projects, snapshots, budgets, milestones, risks, allocations = [], [], [], [], [], []
    used = set()
    for n in range(1, 41):
        while True:
            name = f"{rng.choice(WORDS_A)} {rng.choice(WORDS_B)}"
            if name not in used:
                used.add(name)
                break
        prog = rng.choice(dim_program)
        start = FIRST_MONTH + timedelta(days=rng.randint(0, 540))
        months = rng.randint(6, 20)
        planned_end = month_end(date(start.year + (start.month + months - 1) // 12, (start.month + months - 1) % 12 + 1, 1))
        bac = rng.choice([250, 400, 600, 850, 1200, 1800, 2500, 3500]) * 1000
        cpi = round(rng.uniform(0.84, 1.12), 3)          # cost performance drift
        spi = round(rng.uniform(0.82, 1.08), 3)          # schedule performance drift
        method = rng.choice(METHODS)
        priority = rng.choices(["Critical", "High", "Medium", "Low"], [2, 4, 3, 1])[0]
        pid = f"PRJ-{n:03d}"
        cancelled = n in (17, 33)
        projects.append({
            "project_key": n, "project_id": pid, "project_name": name, "program_key": prog["program_key"],
            "sponsor_department_key": rng.randint(1, len(DEPARTMENTS)), "project_manager": rng.choice(managers),
            "sponsor": rng.choice(sponsors), "methodology": method, "priority": priority,
            "strategic_objective": rng.choice(OBJECTIVES), "planned_start": start.isoformat(),
            "planned_finish": planned_end.isoformat(), "budget_at_completion": bac,
            "lifecycle_stage": "", "is_cancelled": int(cancelled),
        })
        dur = (planned_end - start).days
        last_pct, cum_ac, stage = 0.0, 0.0, "Initiation"
        for m in month_starts(start, AS_OF):
            me = min(month_end(m), AS_OF)
            if cancelled and me > start + timedelta(days=int(dur * 0.4)):
                stage = "Cancelled"
                break
            t = (me - start).days / dur if dur else 1
            pv = round(bac * s_curve(t), 2)
            pct = min(1.0, s_curve(t * spi) if t * spi < 1 else 1.0)
            pct = max(pct, last_pct)
            ev = round(bac * pct, 2)
            month_ac = max(0.0, (ev - bac * last_pct) / cpi * rng.uniform(0.93, 1.07))
            cum_ac += month_ac
            last_pct = pct
            cv, sv = ev - cum_ac, ev - pv
            sched = "Green" if spi >= 0.95 else "Amber" if spi >= 0.88 else "Red"
            cost = "Green" if cpi >= 0.95 else "Amber" if cpi >= 0.9 else "Red"
            scope = rng.choices(["Green", "Amber", "Red"], [8, 2, 0.5])[0]
            overall = "Red" if "Red" in (sched, cost) else "Amber" if "Amber" in (sched, cost, scope) else "Green"
            stage = "Closed" if pct >= 1.0 else "Initiation" if pct < 0.05 else "Planning" if pct < 0.2 else "Execution"
            snapshots.append({
                "snapshot_date": me.isoformat(), "project_key": n, "percent_complete": round(pct, 4),
                "planned_value": pv, "earned_value": ev, "actual_cost": round(cum_ac, 2),
                "cost_variance": round(cv, 2), "schedule_variance": round(sv, 2),
                "schedule_rag": sched, "cost_rag": cost, "scope_rag": scope, "overall_rag": overall,
                "lifecycle_stage": stage,
            })
            for cat, share in (("Labour", 0.62), ("Vendor", 0.23), ("Software", 0.10), ("Other", 0.05)):
                budgets.append({
                    "month_end": month_end(m).isoformat(), "project_key": n, "cost_category": cat,
                    "budget_amount": round(bac * share * (s_curve(t) - s_curve(max(0, t - 30 / dur))), 2) if dur else 0,
                    "actual_amount": round(month_ac * share * rng.uniform(0.85, 1.15), 2),
                })
            if pct >= 1.0:
                break
        projects[-1]["lifecycle_stage"] = stage

        names = ["Business case approved", "Requirements signed off", "Design complete", "Build complete", "User acceptance testing", "Go-live", "Project closure"]
        for k, ms in enumerate(names):
            planned = start + timedelta(days=int(dur * (k + 1) / len(names)))
            slip = int(max(0, rng.gauss((1 - spi) * 120, 12)))
            actual = planned + timedelta(days=slip)
            done = actual <= AS_OF and not (cancelled and planned > start + timedelta(days=int(dur * 0.4)))
            milestones.append({
                "milestone_id": f"{pid}-M{k + 1}", "project_key": n, "milestone_name": ms,
                "planned_date": planned.isoformat(), "forecast_date": actual.isoformat(),
                "actual_date": actual.isoformat() if done else "", "slip_days": slip,
                "status": "Complete" if done else ("Cancelled" if cancelled else "Open"),
            })
        for k in range(rng.randint(2, 7)):
            prob, imp = rng.randint(1, 5), rng.randint(1, 5)
            raised = start + timedelta(days=rng.randint(0, max(1, min(dur, (AS_OF - start).days))))
            st = rng.choices(["Open", "Mitigating", "Closed"], [4, 3, 3])[0]
            risks.append({
                "risk_id": f"{pid}-R{k + 1}", "project_key": n, "category": rng.choice(RISK_CATS),
                "probability": prob, "impact": imp, "risk_score": prob * imp,
                "raised_date": min(raised, AS_OF).isoformat(), "status": st, "owner": rng.choice(people),
            })
        for role in rng.sample(ROLES, rng.randint(3, 6)):
            planned_fte = rng.choice([0.25, 0.5, 0.75, 1.0, 1.5, 2.0])
            allocations.append({
                "project_key": n, "role": role, "planned_fte": planned_fte,
                "actual_fte": round(planned_fte * rng.uniform(0.6, 1.25), 2),
            })

    dim_date = []
    for m in month_starts(FIRST_MONTH, AS_OF):
        me = month_end(m)
        fy = m.year + (1 if m.month >= 4 else 0)                    # fiscal year starts 1 April
        dim_date.append({"date": me.isoformat(), "month_start": m.isoformat(), "year": m.year, "month_number": m.month,
                         "month_name": m.strftime("%b"), "year_month": m.strftime("%Y-%m"),
                         "quarter": f"Q{(m.month - 1) // 3 + 1}", "fiscal_year": f"FY{fy % 100:02d}"})

    write("dim_portfolio.csv", dim_portfolio)
    write("dim_program.csv", dim_program)
    write("dim_department.csv", dim_department)
    write("dim_project.csv", projects)
    write("dim_date.csv", dim_date)
    write("fact_project_snapshot.csv", snapshots)
    write("fact_budget.csv", budgets)
    write("fact_milestone.csv", milestones)
    write("fact_risk.csv", risks)
    write("fact_resource_allocation.csv", allocations)
    for f in sorted(OUT.glob("*.csv")):
        print(f"{f.name}: {sum(1 for _ in f.open()) - 1} rows")


if __name__ == "__main__":
    main()
