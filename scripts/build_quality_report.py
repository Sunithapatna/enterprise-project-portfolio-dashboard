"""Publish the data quality report for GitHub Pages (docs/data-quality/index.html).

Runs the 22-check suite once with the Automated Data Quality Framework into a private folder with its own
history, then copies the report with machine-specific folder paths replaced by repository-relative ones.
Run by hand when the data or suite changes; CI runs the gate itself but never writes to docs/.

Usage:  python scripts/build_quality_report.py   (needs the dqf package installed, see README)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "results" / "_pages"
OUT = ROOT / "docs" / "data-quality" / "index.html"


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    rc = subprocess.run([sys.executable, "-m", "dqf", "run", "--config", "quality/portfolio_data_quality.yaml",
                         "--label", "Portfolio data gate", "--output", str(WORK), "--db", str(WORK / "history.duckdb"),
                         "--fail-under", "100"], cwd=ROOT, check=False).returncode
    if rc != 0:
        print("Report not published: the gate did not pass.")
        return rc
    html = (WORK / "latest" / "report.html").read_text(encoding="utf-8")
    for base in {str(ROOT), ROOT.as_posix(), str(ROOT).replace("\\", "\\\\")}:
        html = html.replace(base + "/", "./").replace(base, ".")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8", newline="\n")
    shutil.rmtree(WORK)
    print(f"Wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
