"""Build the Power BI project (PBIP) for the Enterprise Project Portfolio Management Dashboard.

Writes a text-based Power BI project to powerbi/:
  PortfolioDashboard.pbip                 open this file in Power BI Desktop
  PortfolioDashboard.SemanticModel/       TMDL semantic model (tables, relationships, measures)
  PortfolioDashboard.Report/              PBIR report (pages and visuals as JSON)

Data is loaded from CSV files in a folder set by the DataFolder parameter
(default C:\\PortfolioDashboard\\data\\). All data is synthetic.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "powerbi"
NAME = "PortfolioDashboard"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
DEFAULT_FOLDER = "C:\\PortfolioDashboard\\data\\"
MT = "Key Measures"  # "Measures" is a reserved table name in Power BI
NS = uuid.UUID("6f1c2b1e-5a77-4c55-9b39-2a1d0c9e7f10")

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
V_VISUAL, V_PAGE, V_REPORT = "2.2.0", "2.0.0", "3.0.0"

# model table name -> (csv file, {column: type}); types: int, num, text, date
TABLES = {
    "Portfolio": ("dim_portfolio.csv", {"portfolio_key": "int", "portfolio_name": "text", "portfolio_owner": "text"}),
    "Program": ("dim_program.csv", {"program_key": "int", "program_name": "text", "portfolio_key": "int"}),
    "Department": ("dim_department.csv", {"department_key": "int", "department_name": "text"}),
    "Project": ("dim_project.csv", {
        "project_key": "int", "project_id": "text", "project_name": "text", "program_key": "int",
        "sponsor_department_key": "int", "project_manager": "text", "sponsor": "text", "methodology": "text",
        "priority": "text", "strategic_objective": "text", "planned_start": "date", "planned_finish": "date",
        "budget_at_completion": "num", "lifecycle_stage": "text", "is_cancelled": "int"}),
    "Date": ("dim_date.csv", {
        "date": "date", "month_start": "date", "year": "int", "month_number": "int", "month_name": "text",
        "year_month": "text", "quarter": "text", "fiscal_year": "text"}),
    "Project Snapshot": ("fact_project_snapshot.csv", {
        "snapshot_date": "date", "project_key": "int", "percent_complete": "num", "planned_value": "num",
        "earned_value": "num", "actual_cost": "num", "cost_variance": "num", "schedule_variance": "num",
        "schedule_rag": "text", "cost_rag": "text", "scope_rag": "text", "overall_rag": "text", "lifecycle_stage": "text"}),
    "Budget": ("fact_budget.csv", {
        "month_end": "date", "project_key": "int", "cost_category": "text", "budget_amount": "num", "actual_amount": "num"}),
    "Milestone": ("fact_milestone.csv", {
        "milestone_id": "text", "project_key": "int", "milestone_name": "text", "planned_date": "date",
        "forecast_date": "date", "actual_date": "date", "slip_days": "int", "status": "text"}),
    "Risk": ("fact_risk.csv", {
        "risk_id": "text", "project_key": "int", "category": "text", "probability": "int", "impact": "int",
        "risk_score": "int", "raised_date": "date", "status": "text", "owner": "text"}),
    "Resource Allocation": ("fact_resource_allocation.csv", {
        "project_key": "int", "role": "text", "planned_fte": "num", "actual_fte": "num"}),
}
HIDDEN_KEYS = {"portfolio_key", "program_key", "department_key", "sponsor_department_key", "project_key"}
MONEY = {"budget_at_completion", "planned_value", "earned_value", "actual_cost", "cost_variance",
         "schedule_variance", "budget_amount", "actual_amount"}
RELATIONSHIPS = [
    ("Program", "portfolio_key", "Portfolio", "portfolio_key"),
    ("Project", "program_key", "Program", "program_key"),
    ("Project", "sponsor_department_key", "Department", "department_key"),
    ("Project Snapshot", "project_key", "Project", "project_key"),
    ("Budget", "project_key", "Project", "project_key"),
    ("Milestone", "project_key", "Project", "project_key"),
    ("Risk", "project_key", "Project", "project_key"),
    ("Resource Allocation", "project_key", "Project", "project_key"),
    ("Project Snapshot", "snapshot_date", "Date", "date"),
    ("Budget", "month_end", "Date", "date"),
]

M_TYPE = {"int": "Int64.Type", "num": "type number", "text": "type text", "date": "type date"}
TMDL_TYPE = {"int": "int64", "num": "double", "text": "string", "date": "dateTime"}

USD = "\\$#,0;(\\$#,0);\\$#,0"
# measure name -> (expression, format string, display folder)
SNAP = ("VAR maxDate = MAX ( 'Date'[date] )\nRETURN\n    SUMX (\n        VALUES ( Project[project_key] ),\n"
        "        VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )\n"
        "        RETURN CALCULATE ( SUM ( 'Project Snapshot'[{col}] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap )\n    )")
RAG = ("VAR maxDate = MAX ( 'Date'[date] )\nRETURN\n    COUNTROWS (\n        FILTER (\n            VALUES ( Project[project_key] ),\n"
       "            VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )\n"
       "            RETURN CALCULATE ( SELECTEDVALUE ( 'Project Snapshot'[overall_rag] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap ) = \"{rag}\"\n        )\n    ) + 0")
MEASURES = {
    "Projects": ("DISTINCTCOUNT ( Project[project_key] )", "0", "Portfolio"),
    "Active Projects": ("CALCULATE ( [Projects], Project[lifecycle_stage] IN { \"Initiation\", \"Planning\", \"Execution\" } )", "0", "Portfolio"),
    "Budget at Completion": ("SUM ( Project[budget_at_completion] )", USD, "Portfolio"),
    "Planned Value": (SNAP.format(col="planned_value"), USD, "Earned value"),
    "Earned Value": (SNAP.format(col="earned_value"), USD, "Earned value"),
    "Actual Cost": (SNAP.format(col="actual_cost"), USD, "Earned value"),
    "Cost Variance": ("[Earned Value] - [Actual Cost]", USD, "Earned value"),
    "Schedule Variance": ("[Earned Value] - [Planned Value]", USD, "Earned value"),
    "CPI": ("DIVIDE ( [Earned Value], [Actual Cost] )", "0.00", "Earned value"),
    "SPI": ("DIVIDE ( [Earned Value], [Planned Value] )", "0.00", "Earned value"),
    "Estimate at Completion": ("SUMX (\n    VALUES ( Project[project_key] ),\n    VAR bac = CALCULATE ( SUM ( Project[budget_at_completion] ) )\n    VAR cpi = [CPI]\n    RETURN IF ( ISBLANK ( cpi ) || cpi = 0, bac, bac / cpi )\n)", USD, "Earned value"),
    "Variance at Completion": ("[Budget at Completion] - [Estimate at Completion]", USD, "Earned value"),
    "Percent Complete": ("DIVIDE ( [Earned Value], [Budget at Completion] )", "0.0%", "Earned value"),
    "Projects Red": (RAG.format(rag="Red"), "0", "Health"),
    "Projects Amber": (RAG.format(rag="Amber"), "0", "Health"),
    "Projects Green": (RAG.format(rag="Green"), "0", "Health"),
    "% Projects Red": ("DIVIDE ( [Projects Red], [Projects Red] + [Projects Amber] + [Projects Green] )", "0.0%", "Health"),
    "Budget Amount": ("SUM ( Budget[budget_amount] )", USD, "Budget"),
    "Actual Spend": ("SUM ( Budget[actual_amount] )", USD, "Budget"),
    "Budget Variance": ("[Budget Amount] - [Actual Spend]", USD, "Budget"),
    "Budget Variance %": ("DIVIDE ( [Budget Variance], [Budget Amount] )", "0.0%", "Budget"),
    "Actual Spend FYTD": ("TOTALYTD ( [Actual Spend], 'Date'[date], \"3/31\" )", USD, "Budget"),
    "Milestones Due": ("VAR maxDate = MAX ( 'Date'[date] )\nRETURN CALCULATE ( COUNTROWS ( Milestone ), Milestone[planned_date] <= maxDate, Milestone[status] <> \"Cancelled\" ) + 0", "0", "Schedule"),
    "Milestones On Time": ("VAR maxDate = MAX ( 'Date'[date] )\nRETURN CALCULATE ( COUNTROWS ( Milestone ), Milestone[status] = \"Complete\", Milestone[slip_days] <= 7, Milestone[planned_date] <= maxDate ) + 0", "0", "Schedule"),
    "Milestone On-Time %": ("DIVIDE ( [Milestones On Time], [Milestones Due] )", "0.0%", "Schedule"),
    "Average Slip (days)": ("CALCULATE ( AVERAGE ( Milestone[slip_days] ), Milestone[status] = \"Complete\" )", "0.0", "Schedule"),
    "Open Risks": ("CALCULATE ( COUNTROWS ( Risk ), Risk[status] <> \"Closed\" ) + 0", "0", "Risk"),
    "High Risks": ("CALCULATE ( COUNTROWS ( Risk ), Risk[status] <> \"Closed\", Risk[risk_score] >= 15 ) + 0", "0", "Risk"),
    "Risk Exposure": ("CALCULATE ( SUM ( Risk[risk_score] ), Risk[status] <> \"Closed\" )", "0", "Risk"),
    "Planned FTE": ("SUM ( 'Resource Allocation'[planned_fte] )", "0.0", "Resources"),
    "Actual FTE": ("SUM ( 'Resource Allocation'[actual_fte] )", "0.0", "Resources"),
    "Utilization %": ("DIVIDE ( [Actual FTE], [Planned FTE] )", "0.0%", "Resources"),
}
DESCRIPTIONS = {
    "Projects": "Number of distinct projects in the current filter context.",
    "Active Projects": "Projects in the Initiation, Planning or Execution stage (excludes Closed and Cancelled).",
    "Budget at Completion": "Total approved budget (BAC) of the projects in context.",
    "Planned Value": "Planned value (PV) from each project's latest snapshot on or before the selected month, summed across projects.",
    "Earned Value": "Budget at completion x percent complete, from each project's latest snapshot on or before the selected month.",
    "Actual Cost": "Actual cost (AC) from each project's latest snapshot on or before the selected month, summed across projects.",
    "Cost Variance": "Earned value minus actual cost. Negative means more was spent than the work completed was worth.",
    "Schedule Variance": "Earned value minus planned value. Negative means less work was completed than planned.",
    "CPI": "Cost performance index: earned value / actual cost. Below 1.00 means over budget for the work done.",
    "SPI": "Schedule performance index: earned value / planned value. Below 1.00 means behind schedule.",
    "Estimate at Completion": "Forecast final cost: each project's budget at completion / CPI (budget itself where no cost is recorded yet), summed.",
    "Variance at Completion": "Budget at completion minus estimate at completion. Negative means a forecast overrun.",
    "Percent Complete": "Earned value as a share of budget at completion.",
    "Projects Red": "Projects whose latest overall RAG status on or before the selected month is Red.",
    "Projects Amber": "Projects whose latest overall RAG status on or before the selected month is Amber.",
    "Projects Green": "Projects whose latest overall RAG status on or before the selected month is Green.",
    "% Projects Red": "Red projects as a share of projects with a RAG status.",
    "Budget Amount": "Sum of monthly budget lines in context (budget phased by month and cost category).",
    "Actual Spend": "Sum of monthly actual spend lines in context.",
    "Budget Variance": "Budget amount minus actual spend. Negative means overspent against the phased budget.",
    "Budget Variance %": "Budget variance as a share of budget amount.",
    "Actual Spend FYTD": "Actual spend for the fiscal year to date (fiscal year ends 31 March).",
    "Milestones Due": "Milestones planned on or before the selected month, excluding cancelled milestones.",
    "Milestones On Time": "Completed milestones finished within 7 days of plan, among milestones due by the selected month.",
    "Milestone On-Time %": "Completed milestones finished within 7 days of plan, as a share of milestones due by the selected month.",
    "Average Slip (days)": "Average days between planned and actual completion for completed milestones.",
    "Open Risks": "Risks with any status other than Closed.",
    "High Risks": "Open risks with a score (probability x impact) of 15 or more.",
    "Risk Exposure": "Sum of risk scores of open risks.",
    "Planned FTE": "Planned full-time equivalent staff allocated to projects.",
    "Actual FTE": "Actual full-time equivalent staff working on projects.",
    "Utilization %": "Actual FTE as a share of planned FTE.",
}


def tag(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


def q(name: str) -> str:
    """Quote a TMDL object name when needed."""
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else "'" + name.replace("'", "''") + "'"


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, obj):
    write(path, json.dumps(obj, indent=2) + "\n")


def check_csv_headers():
    for table, (file, cols) in TABLES.items():
        with (DATA / file).open(encoding="utf-8") as f:
            header = next(csv.reader(f))
        if header != list(cols):
            raise SystemExit(f"{table}: CSV header {header} does not match model columns {list(cols)}")


# ---------------------------------------------------------------- semantic model (TMDL)
def table_tmdl(table: str) -> str:
    file, cols = TABLES[table]
    lines = [f"table {q(table)}", f"\tlineageTag: {tag(table)}", ""]
    for col, t in cols.items():
        lines += [f"\tcolumn {q(col)}", f"\t\tdataType: {TMDL_TYPE[t]}"]
        if t == "date":
            lines.append("\t\tformatString: yyyy-mm-dd")
        elif col in MONEY:
            lines.append(f"\t\tformatString: {USD}")
        elif t == "int":
            lines.append("\t\tformatString: 0")
        if col in HIDDEN_KEYS:
            lines.append("\t\tisHidden")
        lines += [f"\t\tlineageTag: {tag(table, col)}",
                  f"\t\tsummarizeBy: {'sum' if t == 'num' and col in MONEY else 'none'}",
                  f"\t\tsourceColumn: {col}", "",
                  "\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in cols.items())
    m = [
        "let",
        '    Folder = if Text.EndsWith(DataFolder, "\\") then DataFolder else DataFolder & "\\",',
        f'    Source = Csv.Document(File.Contents(Folder & "{file}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        "    BlanksAsNull = Table.ReplaceValue(Promoted, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),",
        f'    Typed = Table.TransformColumnTypes(BlanksAsNull, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ]
    lines += [f"\tpartition {q(table)} = m", "\t\tmode: import", "\t\tsource ="]
    lines += ["\t\t\t\t" + x for x in m]
    lines += ["", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(lines)


def measures_tmdl() -> str:
    lines = [f"table {q(MT)}", f"\tlineageTag: {tag(MT)}", ""]
    for name, (expr, fmt, folder) in MEASURES.items():
        expr_lines = expr.split("\n")
        if len(expr_lines) == 1:
            lines.append(f"\tmeasure {q(name)} = {expr}")
        else:
            lines.append(f"\tmeasure {q(name)} =")
            lines += ["\t\t\t" + x for x in expr_lines]
        lines += [f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {folder}", f"\t\tlineageTag: {tag('Measures', name)}"]
        lines.append("")
    lines += [
        "\tcolumn Placeholder",
        "\t\tdataType: int64",
        "\t\tformatString: 0",
        "\t\tisHidden",
        f"\t\tlineageTag: {tag('Measures', 'Placeholder')}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [Placeholder]",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        f"\tpartition {q(MT)} = calculated",
        "\t\tmode: import",
        '\t\tsource = ROW ( "Placeholder", 0 )',
        "",
        "\tannotation PBI_Id = " + tag("Measures", "id").replace("-", ""),
        "",
    ]
    # descriptions use TMDL /// doc comments, placed directly above the measure declaration
    out = []
    for line in lines:
        m = re.match(r"\tmeasure ('[^']*'|\S+) =", line)
        if m:
            name = m.group(1).strip("'").replace("''", "'")
            if name in DESCRIPTIONS:
                out.append(f"\t/// {DESCRIPTIONS[name]}")
        out.append(line)
    return "\n".join(out)


def build_model():
    d = SM / "definition"
    write_json(SM / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    write_json(SM / ".pbi" / "editorSettings.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/editorSettings/1.0.0/schema.json",
        "autodetectRelationships": False, "parallelQueryLoading": True, "typeDetectionEnabled": False,
        "relationshipImportEnabled": False, "relationshipRefreshEnabled": False})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    refs = "\n".join(f"ref table {q(t)}" for t in [MT, *TABLES])
    write(d / "model.tmdl", "\n".join([
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        'annotation __PBI_TimeIntelligenceEnabled = 0',
        "",
        "annotation PBI_QueryOrder = " + json.dumps(["DataFolder", *TABLES]),
        "",
        refs,
        "",
    ]))
    write(d / "expressions.tmdl", "\n".join([
        f'expression DataFolder = "{DEFAULT_FOLDER}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {tag('DataFolder')}",
        "",
        "\tannotation PBI_ResultType = Text",
        "",
    ]))
    rels = []
    for frm, fc, to, tc in RELATIONSHIPS:
        rels += [f"relationship {tag('rel', frm, fc, to, tc)}", f"\tfromColumn: {q(frm)}.{q(fc)}", f"\ttoColumn: {q(to)}.{q(tc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rels))
    for t in TABLES:
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t))
    write(d / "tables" / f"{MT}.tmdl", measures_tmdl())


# ---------------------------------------------------------------- report (PBIR)
def lit(v) -> dict:
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def field(ref: str) -> dict:
    """'Measures.CPI' -> measure; 'Table.column' -> column."""
    entity, prop = ref.rsplit(".", 1)
    if entity == "Measures":
        entity = MT
        f = {"Measure": {"Expression": {"SourceRef": {"Entity": MT}}, "Property": prop}}
    else:
        f = {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}
    return {"field": f, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


LABELS = {
    "Portfolio.portfolio_name": "Portfolio", "Date.year_month": "Month",
    "Project.project_id": "ID", "Project.project_name": "Project", "Program.program_name": "Program",
    "Project.project_manager": "Project manager", "Project.lifecycle_stage": "Stage",
    "Measures.Projects Green": "Green", "Measures.Projects Amber": "Amber", "Measures.Projects Red": "Red",
"Measures.Percent Complete": "% complete",
    "Budget.cost_category": "Cost category",
    "Milestone.milestone_name": "Milestone", "Milestone.planned_date": "Planned", "Milestone.forecast_date": "Forecast",
    "Milestone.slip_days": "Slip (days)", "Milestone.status": "Status",
    "Risk.risk_id": "Risk ID", "Risk.category": "Category", "Risk.probability": "Probability", "Risk.impact": "Impact",
    "Risk.risk_score": "Score", "Risk.status": "Status", "Risk.owner": "Owner",
    "Resource Allocation.role": "Role",
}


WIDE = {"Project.project_name": 2.0, "Program.program_name": 2.0, "Project.project_manager": 1.5,
        "Milestone.milestone_name": 2.0, "Risk.owner": 1.5, "Measures.Variance at Completion": 2.2,
        "Project.lifecycle_stage": 1.2, "Risk.category": 1.2, "Milestone.planned_date": 1.1, "Milestone.forecast_date": 1.1}

BAR = {"categoryAxis": [{"properties": {"maxMarginFactor": lit(40)}}]}


def proj(ref: str) -> dict:
    p = field(ref)
    if ref in LABELS:
        p["displayName"] = LABELS[ref]
    return p


class Page:
    def __init__(self, name: str, title: str):
        self.name, self.title, self.visuals = name, title, []

    def add(self, vtype, x, y, w, h, roles=None, title=None, objects=None, sort=None):
        n = len(self.visuals)
        vis = {"visualType": vtype, "drillFilterOtherVisuals": True}
        if roles:
            vis["query"] = {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}}
            if sort:
                ref, direction = sort
                fld = field(ref)["field"]
                vis["query"]["sortDefinition"] = {"sort": [{"field": fld, "direction": direction}], "isDefaultSort": True}
        if objects:
            vis["objects"] = dict(objects)
        if vtype == "tableEx" and roles:
            refs = roles["Values"]
            wts = [WIDE.get(f, 1.0) for f in refs]
            usable = w - 40
            vis.setdefault("objects", {})["columnWidth"] = [
                {"properties": {"value": lit(round(usable * wt / sum(wts), 1))},
                 "selector": {"metadata": field(f)["queryRef"]}} for f, wt in zip(refs, wts, strict=True)]
        container = {
            "title": [{"properties": {"show": lit(bool(title)), **({"text": lit(title)} if title else {})}}],
        }
        if vtype not in ("textbox", "shape"):
            container["border"] = [{"properties": {"show": lit(True), "color": color("#DCE4EF"), "radius": lit(8)}}]
            container["dropShadow"] = [{"properties": {"show": lit(False)}}]
        vis["visualContainerObjects"] = container
        self.visuals.append({
            "$schema": f"{SCHEMA}/visualContainer/{V_VISUAL}/schema.json",
            "name": f"{self.name}_v{n:02d}",
            "position": {"x": x, "y": y, "z": n * 1000, "width": w, "height": h, "tabOrder": n * 1000},
            "visual": vis,
        })


def textbox(page: Page, x, y, w, h, text, size=20, bold=True, colour="#0B1A33"):
    page.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": [{"textRuns": [{
        "value": text, "textStyle": {"fontSize": f"{size}pt", "fontWeight": "bold" if bold else "normal", "color": colour}}]}]}}]})


SLICER = {"data": [{"properties": {"mode": lit("Dropdown")}}],
          "header": [{"properties": {"show": lit(True), "textSize": lit(10)}}]}

TABLE = {"values": [{"properties": {"fontSize": lit(10)}}],
         "columnHeaders": [{"properties": {"fontSize": lit(10), "bold": lit(True)}}],
         "grid": [{"properties": {"rowPadding": lit(4)}}]}


def header(page: Page, subtitle: str):
    textbox(page, 24, 8, 880, 48, page.title, 20)
    textbox(page, 24, 54, 900, 34, subtitle, 10, False, "#4A5B76")
    page.add("slicer", 940, 16, 150, 58, {"Values": ["Portfolio.portfolio_name"]}, None, SLICER)
    page.add("slicer", 1106, 16, 150, 58, {"Values": ["Date.year_month"]}, None, SLICER)


def cards(page: Page, measures: list[str], y=90, h=96):
    w = (1232 - 16 * (len(measures) - 1)) // len(measures)
    for i, m in enumerate(measures):
        page.add("card", 24 + i * (w + 16), y, w, h, {"Values": [f"Measures.{m}"]}, None,
                 {"labels": [{"properties": {"fontSize": lit(22), "color": color("#0B1A33")}}],
                  "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10)}}]})


def build_report():
    pages = []

    p = Page("overview", "Portfolio executive overview")
    header(p, "Health, cost and schedule performance across 40 synthetic projects. Earned value as of the latest month selected.")
    cards(p, ["Active Projects", "Budget at Completion", "CPI", "SPI", "% Projects Red"])
    p.add("barChart", 24, 202, 400, 250, {"Category": ["Portfolio.portfolio_name"], "Y": ["Measures.Projects Green", "Measures.Projects Amber", "Measures.Projects Red"]},
          "Project health by portfolio (latest status)",
          {"dataPoint": [{"properties": {"fill": color("#15803D")}, "selector": {"metadata": f"{MT}.Projects Green"}},
                         {"properties": {"fill": color("#D97706")}, "selector": {"metadata": f"{MT}.Projects Amber"}},
                         {"properties": {"fill": color("#B91C1C")}, "selector": {"metadata": f"{MT}.Projects Red"}}], **BAR})
    p.add("lineChart", 440, 202, 816, 250, {"Category": ["Date.year_month"], "Y": ["Measures.CPI", "Measures.SPI"]},
          "Cost (CPI) and schedule (SPI) performance over time, 1.00 = on plan", sort=("Date.year_month", "Ascending"))
    p.add("tableEx", 24, 468, 1232, 236, {"Values": ["Project.project_id", "Project.project_name", "Program.program_name", "Project.project_manager",
                                                    "Project.lifecycle_stage", "Measures.Percent Complete", "Measures.CPI", "Measures.SPI",
                                                    "Measures.Variance at Completion"]},
          "Project performance", objects=TABLE, sort=("Measures.CPI", "Ascending"))
    pages.append(p)

    p = Page("financials", "Financial performance")
    header(p, "Monthly budget against actual spend, cost categories and forecast at completion (fiscal year starts 1 April).")
    cards(p, ["Budget Amount", "Actual Spend", "Budget Variance %", "Estimate at Completion", "Variance at Completion"])
    p.add("clusteredColumnChart", 24, 202, 1232, 250, {"Category": ["Date.year_month"], "Y": ["Measures.Budget Amount", "Measures.Actual Spend"]},
          "Budget vs actual spend by month", sort=("Date.year_month", "Ascending"))
    p.add("clusteredBarChart", 24, 468, 400, 236, {"Category": ["Budget.cost_category"], "Y": ["Measures.Actual Spend"]},
          "Actual spend by cost category", sort=("Measures.Actual Spend", "Descending"))
    p.add("clusteredBarChart", 440, 468, 816, 236, {"Category": ["Program.program_name"], "Y": ["Measures.Variance at Completion"]},
          "Forecast variance at completion by program (negative = overrun)", sort=("Measures.Variance at Completion", "Ascending"))
    pages.append(p)

    p = Page("schedule", "Schedule and milestones")
    header(p, "Milestone delivery against plan. On time = completed within 7 days of the planned date.")
    cards(p, ["Milestones Due", "Milestones On Time", "Milestone On-Time %", "Average Slip (days)", "SPI"])
    p.add("clusteredBarChart", 24, 202, 400, 502, {"Category": ["Portfolio.portfolio_name"], "Y": ["Measures.Average Slip (days)"]},
          "Average milestone slip by portfolio (days)", objects=BAR, sort=("Measures.Average Slip (days)", "Descending"))
    p.add("tableEx", 440, 202, 816, 502, {"Values": ["Project.project_name", "Milestone.milestone_name", "Milestone.planned_date",
                                                    "Milestone.forecast_date", "Milestone.slip_days", "Milestone.status"]},
          "Milestone register", objects=TABLE, sort=("Milestone.slip_days", "Descending"))
    pages.append(p)

    p = Page("risks", "Risks and resources")
    header(p, "Open risks scored probability x impact (1 to 25; 15 or more is high), and planned against actual staffing.")
    cards(p, ["Open Risks", "High Risks", "Risk Exposure", "Planned FTE", "Utilization %"])
    p.add("clusteredBarChart", 24, 202, 400, 250, {"Category": ["Risk.category"], "Y": ["Measures.Open Risks"]},
          "Open risks by category", sort=("Measures.Open Risks", "Descending"))
    p.add("clusteredColumnChart", 440, 202, 816, 250, {"Category": ["Resource Allocation.role"], "Y": ["Measures.Planned FTE", "Measures.Actual FTE"]},
          "Planned vs actual FTE by role", sort=("Measures.Planned FTE", "Descending"))
    p.add("tableEx", 24, 468, 1232, 236, {"Values": ["Risk.risk_id", "Project.project_name", "Risk.category", "Risk.probability", "Risk.impact",
                                                    "Risk.risk_score", "Risk.status", "Risk.owner"]},
          "Risk register", objects=TABLE, sort=("Risk.risk_score", "Descending"))
    pages.append(p)

    d = RP / "definition"
    write_json(RP / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    theme_name = "PortfolioTheme.json"
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {"name": theme_name, "reportVersionAtImport": {"visual": V_VISUAL, "report": V_REPORT, "page": V_PAGE},
                                            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": theme_name, "path": theme_name, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    })
    write_json(RP / "StaticResources" / "RegisteredResources" / theme_name, {
        "name": "Portfolio Navy Teal",
        "dataColors": ["#0F766E", "#1E3A66", "#2DD4BF", "#D97706", "#B91C1C", "#64748B", "#38BDF8", "#7C3AED"],
        "background": "#FFFFFF", "foreground": "#0B1A33", "tableAccent": "#0F766E",
        "good": "#15803D", "neutral": "#D97706", "bad": "#B91C1C",
        "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": "#0B1A33"},
                        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": "#4A5B76"}},
    })
    write_json(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                            "pageOrder": [pg.name for pg in pages], "activePageName": pages[0].name})
    for pg in pages:
        write_json(d / "pages" / pg.name / "page.json", {
            "$schema": f"{SCHEMA}/page/{V_PAGE}/schema.json", "name": pg.name, "displayName": pg.title,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": color("#F5F8FC"), "transparency": lit(0)}}]}})
        for v in pg.visuals:
            write_json(d / "pages" / pg.name / "visuals" / v["name"] / "visual.json", v)


def main():
    check_csv_headers()
    if OUT.exists():
        shutil.rmtree(OUT)
    build_model()
    build_report()
    write_json(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    n = sum(1 for _ in OUT.rglob("*") if _.is_file())
    print(f"Wrote {n} files to {OUT}")


if __name__ == "__main__":
    main()
