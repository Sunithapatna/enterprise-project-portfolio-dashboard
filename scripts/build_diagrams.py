"""Draw the documentation diagrams as SVG (star schema and solution architecture).

python scripts/build_diagrams.py   ->  docs/images/star-schema.svg, docs/images/architecture.svg
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def star_schema() -> str:
    W, H = 1140, 560
    boxes = {
        "Portfolio": (30, 40, "dim", "5 rows", "portfolio_key, name, owner"),
        "Program": (30, 210, "dim", "10 rows", "program_key, name, portfolio_key"),
        "Department": (30, 380, "dim", "6 rows", "department_key, name"),
        "Project": (345, 190, "dim", "40 rows", "project_key, id, name, manager,", "stage, budget_at_completion"),
        "Project Snapshot": (640, 20, "fact", "393 rows · project × month", "PV, EV, AC, % complete, RAG"),
        "Budget": (640, 128, "fact", "1,572 rows · project × month × category", "budget_amount, actual_amount"),
        "Milestone": (640, 236, "fact", "280 rows · one per milestone", "planned, forecast, actual, slip"),
        "Risk": (640, 344, "fact", "179 rows · one per risk", "probability, impact, score, status"),
        "Resource Allocation": (640, 452, "fact", "185 rows · project × role", "planned_fte, actual_fte"),
        "Date": (915, 74, "dim", "22 rows · month end", "date, year_month, fiscal_year"),
    }
    BW = {"Project": 230}

    def w(n):
        return BW.get(n, 250 if boxes[n][2] == "fact" else 205)

    def h(n):
        return 70 + (18 if len(boxes[n]) > 5 else 0)

    def box(n):
        x, y, k, sub, *lines = boxes[n]
        ww, hh = w(n), h(n)
        col = "#0F766E" if k == "fact" else "#1E3A66"
        s = f'<g><rect x="{x}" y="{y}" width="{ww}" height="{hh}" rx="10" fill="#FFFFFF" stroke="{col}" stroke-width="1.5"/>'
        s += f'<path d="M{x} {y + 10} a10 10 0 0 1 10 -10 h{ww - 20} a10 10 0 0 1 10 10 v18 h-{ww} z" fill="{col}"/>'
        s += f'<text x="{x + 12}" y="{y + 19}" class="t">{n}</text><text x="{x + ww - 10}" y="{y + 19}" class="k" text-anchor="end">{"FACT" if k == "fact" else "DIMENSION"}</text>'
        s += f'<text x="{x + 12}" y="{y + 46}" class="s">{sub}</text>'
        for i, line in enumerate(lines):
            s += f'<text x="{x + 12}" y="{y + 64 + 18 * i}" class="c">{line}</text>'
        return s + "</g>"

    def anchor(n, side):
        x, y = boxes[n][0], boxes[n][1]
        ww, hh = w(n), h(n)
        return {"r": (x + ww, y + hh / 2), "l": (x, y + hh / 2), "b": (x + ww / 2, y + hh), "t": (x + ww / 2, y)}[side]

    rels = [("Portfolio", "b", "Program", "t"), ("Program", "r", "Project", "l"), ("Department", "r", "Project", "l")]
    rels += [("Project", "r", f, "l") for f in ["Project Snapshot", "Budget", "Milestone", "Risk", "Resource Allocation"]]
    rels += [("Date", "l", "Project Snapshot", "r"), ("Date", "l", "Budget", "r")]
    lines = ""
    for a, sa, b, sb in rels:
        (x1, y1), (x2, y2) = anchor(a, sa), anchor(b, sb)
        if sa == "b":
            d = f"M{x1} {y1} L{x2} {y2}"
        else:
            mx = (x1 + x2) / 2
            d = f"M{x1} {y1} C{mx} {y1} {mx} {y2} {x2} {y2}"
        lines += f'<path d="{d}" class="ln"/>'
        # cardinality labels
        o1 = (x1 + (8 if sa == "r" else -14 if sa == "l" else 6), y1 + (-6 if sa in "rl" else 16))
        o2 = (x2 + (-14 if sb == "l" else 8 if sb == "r" else 6), y2 + (-6 if sb in "rl" else -6))
        lines += f'<text x="{o1[0]}" y="{o1[1]}" class="card">1</text><text x="{o2[0]}" y="{o2[1]}" class="card">*</text>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d" font-family="Segoe UI, -apple-system, Roboto, Helvetica, Arial, sans-serif">
    <title id="t">Star schema of the portfolio dashboard</title>
    <desc id="d">Five fact tables (project snapshot, budget, milestone, risk, resource allocation) related to the Project dimension; Project rolls up to Program and Portfolio and links to Department; the Date dimension filters the snapshot and budget facts. All relationships are one-to-many, single direction.</desc>
    <style>.t{{font-size:14px;font-weight:600;fill:#fff}}.k{{font-size:9.5px;letter-spacing:.08em;fill:#CFE3F5}}.s{{font-size:12px;fill:#4A5B76}}.c{{font-size:12px;fill:#0B1A33}}.ln{{fill:none;stroke:#8AA0BD;stroke-width:1.6}}.card{{font-size:12px;font-weight:700;fill:#4A5B76}}</style>
    <rect width="{W}" height="{H}" rx="14" fill="#F5F8FC"/>
    {lines}
    {"".join(box(n) for n in boxes)}
    <text x="{W - 20}" y="{H - 14}" text-anchor="end" class="s">1 → * one-to-many, single-direction filters · synthetic data</text>
    </svg>'''
    return svg


def architecture() -> str:
    W, H = 1140, 330
    steps = [
        ("1", "Synthetic data", "Python generator,", "fixed seed"),
        ("2", "CSV star schema", "10 files, 5 facts", "and 5 dimensions"),
        ("3", "Data quality gate", "22 checks with the", "DQ Framework"),
        ("4", "Power Query", "typed CSV load,", "DataFolder parameter"),
        ("5", "Semantic model", "TMDL, 10 relationships,", "32 DAX measures"),
        ("6", "Power BI report", "PBIR, 4 pages,", "slicers, cross-filtering"),
    ]
    bw, gap, x0, y0 = 162, 26, 24, 40
    out = []
    for i, (n, t, a, b) in enumerate(steps):
        x = x0 + i * (bw + gap)
        col = "#0F766E" if i in (2,) else "#1E3A66"
        out.append(f'<rect x="{x}" y="{y0}" width="{bw}" height="104" rx="12" fill="#FFFFFF" stroke="{col}" stroke-width="1.5"/>')
        out.append(f'<circle cx="{x + 22}" cy="{y0 + 24}" r="12" fill="{col}"/><text x="{x + 22}" y="{y0 + 28}" text-anchor="middle" class="n">{n}</text>')
        out.append(f'<text x="{x + 42}" y="{y0 + 29}" class="h">{t}</text>')
        out.append(f'<text x="{x + 14}" y="{y0 + 62}" class="s">{a}</text><text x="{x + 14}" y="{y0 + 80}" class="s">{b}</text>')
        if i:
            ax = x - gap
            out.append(f'<path d="M{ax + 3} {y0 + 52} H{x - 5}" class="ar" marker-end="url(#a)"/>')
    # browser demo branch from CSV
    cx = x0 + 1 * (bw + gap) + bw / 2
    out.append(f'<path d="M{cx} {y0 + 104} V{y0 + 150} H{x0 + 3 * (bw + gap) - 6}" class="ar dash" marker-end="url(#a)"/>')
    bx = x0 + 3 * (bw + gap)
    out.append(
        f'<rect x="{bx}" y="{y0 + 124}" width="{W - x0 - bx}" height="52" rx="12" fill="#FFFFFF" stroke="#2DD4BF" stroke-width="1.5" stroke-dasharray="5 4"/>'
    )
    out.append(f'<text x="{bx + 14}" y="{y0 + 146}" class="h2">Browser demo (GitHub Pages)</text>')
    out.append(
        f'<text x="{bx + 14}" y="{y0 + 165}" class="s">Same CSV data and measure logic in JavaScript, tested against the Python reference</text>'
    )
    # CI band
    out.append(f'<rect x="{x0}" y="{y0 + 196}" width="{W - 2 * x0}" height="62" rx="12" fill="#0B1A33"/>')
    out.append(f'<text x="{x0 + 18}" y="{y0 + 222}" class="ci">GitHub Actions on every push</text>')
    out.append(
        f'<text x="{x0 + 18}" y="{y0 + 243}" class="cis">Regenerate data, report and docs and confirm nothing drifted  ·  tests on data, report and measure values  ·  '
        f"JSON schema validation  ·  data quality gate (score must be 100)</text>"
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d" font-family="Segoe UI, -apple-system, Roboto, Helvetica, Arial, sans-serif">
<title id="t">Solution architecture</title>
<desc id="d">Synthetic data is generated as CSV files, checked by a data quality gate, loaded with Power Query into a TMDL semantic model with DAX measures, and shown in a four-page Power BI report. A browser demo reuses the CSV data. GitHub Actions rebuilds and tests everything on each push.</desc>
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#8AA0BD"/></marker></defs>
<style>.n{{font-size:12px;font-weight:700;fill:#fff}}.h{{font-size:14px;font-weight:600;fill:#0B1A33}}.h2{{font-size:13.5px;font-weight:600;fill:#0B1A33}}.s{{font-size:12px;fill:#4A5B76}}.ar{{fill:none;stroke:#8AA0BD;stroke-width:1.6}}.dash{{stroke-dasharray:5 4}}.ci{{font-size:13.5px;font-weight:600;fill:#2DD4BF}}.cis{{font-size:12px;fill:#CFE3F5}}</style>
<rect width="{W}" height="{H}" rx="14" fill="#F5F8FC"/>
{"".join(out)}
</svg>'''


def main():
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    (out / "star-schema.svg").write_text(star_schema(), encoding="utf-8")
    (out / "architecture.svg").write_text(architecture(), encoding="utf-8")
    print("Wrote docs/images/star-schema.svg and docs/images/architecture.svg")


if __name__ == "__main__":
    main()
