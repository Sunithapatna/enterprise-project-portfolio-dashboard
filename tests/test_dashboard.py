"""Tests for the synthetic data, the Power BI project definition and the headline measures."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_pbip  # noqa: E402
import reference_measures as ref  # noqa: E402

REPORT = ROOT / "powerbi" / "PortfolioDashboard.Report" / "definition"
MODEL = ROOT / "powerbi" / "PortfolioDashboard.SemanticModel" / "definition"


@pytest.fixture(scope="module")
def tables():
    return ref.load()


# ---------------------------------------------------------------- data
EXPECTED_ROWS = {"dim_portfolio": 5, "dim_program": 10, "dim_department": 6, "dim_project": 40, "dim_date": 22,
                 "fact_project_snapshot": 393, "fact_budget": 1572, "fact_milestone": 280, "fact_risk": 179,
                 "fact_resource_allocation": 185}


@pytest.mark.parametrize("name,rows", EXPECTED_ROWS.items())
def test_row_counts(name, rows):
    assert len(pd.read_csv(ROOT / "data" / f"{name}.csv")) == rows


def test_csv_headers_match_model():
    build_pbip.check_csv_headers()  # raises SystemExit on mismatch


def test_snapshots_are_cumulative(tables):
    s = tables["fact_project_snapshot"].sort_values(["project_key", "snapshot_date"])
    for col in ("earned_value", "actual_cost", "percent_complete"):
        assert (s.groupby("project_key")[col].diff().dropna() >= -0.01).all(), col


def test_no_real_looking_personal_data():
    text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "data").glob("*.csv"))
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), "email address found in data"
    assert not re.search(r"\b\d{3}[- ]\d{3}[- ]\d{4}\b", text), "phone number found in data"


# ---------------------------------------------------------------- report definition
def _visuals():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(REPORT.glob("pages/*/visuals/*/visual.json"))]


def test_four_pages_in_order():
    pages = json.loads((REPORT / "pages" / "pages.json").read_text(encoding="utf-8"))
    assert pages["pageOrder"] == ["overview", "financials", "schedule", "risks"]


def test_every_field_in_the_report_exists_in_the_model():
    columns = {(t, c) for t, (_, cols) in build_pbip.TABLES.items() for c in cols}
    measures = set(build_pbip.MEASURES)
    used = 0
    for v in _visuals():
        for role in v["visual"].get("query", {}).get("queryState", {}).values():
            for proj in role["projections"]:
                f = proj["field"]
                if "Measure" in f:
                    assert f["Measure"]["Expression"]["SourceRef"]["Entity"] == build_pbip.MT
                    assert f["Measure"]["Property"] in measures
                else:
                    c = f["Column"]
                    assert (c["Expression"]["SourceRef"]["Entity"], c["Property"]) in columns
                used += 1
    assert used > 60


def test_every_measure_is_documented():
    assert set(build_pbip.MEASURES) == set(build_pbip.DESCRIPTIONS)
    tmdl = (MODEL / "tables" / f"{build_pbip.MT}.tmdl").read_text(encoding="utf-8")
    assert tmdl.count("\tmeasure ") == len(build_pbip.MEASURES) == 32


def test_no_tenant_or_personal_paths_in_report():
    text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "powerbi").rglob("*") if p.is_file())
    assert "C:\\PortfolioDashboard\\data\\" in text
    for bad in ("tenant", "onmicrosoft", "sharepoint.com", "powerbi.com/groups", "\\Users\\"):
        assert bad.lower() not in text.lower(), bad


# ---------------------------------------------------------------- measures
def test_values_verified_in_power_bi_desktop(tables):
    """Card values read from the report in Power BI Desktop on 29 November 2026 (no slicers selected)."""
    v = ref.compute(tables)
    assert v["Active Projects"] == 27
    assert round(v["Budget at Completion"] / 1e6) == 62
    assert f"{v['CPI']:.2f}" == "0.98" and f"{v['SPI']:.2f}" == "0.98"
    assert f"{v['% Projects Red']:.1%}" == "35.0%"
    assert round(v["Budget Amount"] / 1e6) == 46 and round(v["Actual Spend"] / 1e6) == 46
    assert f"{v['Budget Variance %']:.1%}" == "-1.4%"
    assert round(v["Estimate at Completion"] / 1e6) == 64 and round(v["Variance at Completion"] / 1e6) == -2
    assert (v["Milestones Due"], v["Milestones On Time"]) == (180, 100)
    assert f"{v['Milestone On-Time %']:.1%}" == "55.6%" and f"{v['Average Slip (days)']:.1f}" == "8.2"
    assert (v["Open Risks"], v["High Risks"], v["Risk Exposure"]) == (132, 30, 1278)
    assert f"{v['Planned FTE']:.1f}" == "202.0" and f"{v['Utilization %']:.1%}" == "93.5%"


def test_expected_values_file_is_current(tables):
    saved = json.loads((ROOT / "docs" / "sample-results" / "expected_values.json").read_text(encoding="utf-8"))
    for s in saved:
        assert s["values"] == ref.compute(tables, s["portfolio"], s["month"]), s["label"]


def test_portfolios_add_up_to_the_total(tables):
    total = ref.compute(tables)
    parts = [ref.compute(tables, p) for p in tables["dim_portfolio"].portfolio_name]
    for k in ("Active Projects", "Budget at Completion", "Earned Value", "Actual Cost", "Milestones Due", "Open Risks", "Risk Exposure"):
        assert sum(p[k] for p in parts) == pytest.approx(total[k]), k


def test_as_of_month_moves_earned_value_back_in_time(tables):
    mar, oct_ = ref.compute(tables, month="2026-03"), ref.compute(tables)
    assert mar["as_of"] == "2026-03-31"
    assert mar["Earned Value"] < oct_["Earned Value"]
    assert mar["Milestones Due"] < oct_["Milestones Due"]
