"""Package the Power BI project and the synthetic data into download/PortfolioDashboard.zip.

The zip extracts to a PortfolioDashboard/ folder. Extracted to C:\\ it matches the report's default
DataFolder (C:\\PortfolioDashboard\\data\\), so the report refreshes with no settings to change.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "download" / "PortfolioDashboard.zip"
FIXED_TIME = (2026, 11, 30, 0, 0, 0)  # fixed timestamps so the zip is reproducible

README = """Enterprise Project Portfolio Management Dashboard (synthetic data)

1. Extract this zip to C:\\  so that this file is at C:\\PortfolioDashboard\\README.txt
2. Double-click C:\\PortfolioDashboard\\PortfolioDashboard.pbip (opens in Power BI Desktop)
3. Click Refresh on the Home ribbon to load the data.

Extracted somewhere else? In Power BI Desktop: Home > Transform data (arrow) > Edit parameters,
set DataFolder to the full path of the data folder (the trailing backslash is optional), then Refresh.

Power BI Desktop is free (Windows only). All data is synthetic and describes a fictional organization.
Source and documentation: https://github.com/Sunithapatna/enterprise-project-portfolio-dashboard
"""

SKIP = {"localSettings.json", "cache.abf", ".gitignore"}


def add(z: zipfile.ZipFile, arcname: str, data: bytes):
    info = zipfile.ZipInfo(arcname, FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, data)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in (ROOT / "powerbi").rglob("*") if p.is_file() and p.name not in SKIP)
    files += sorted((ROOT / "data").glob("*.csv"))
    with zipfile.ZipFile(OUT, "w") as z:
        add(z, "PortfolioDashboard/README.txt", README.replace("\n", "\r\n").encode())
        for p in files:
            rel = p.relative_to(ROOT / "powerbi") if p.is_relative_to(ROOT / "powerbi") else p.relative_to(ROOT)
            add(z, f"PortfolioDashboard/{rel.as_posix()}", p.read_bytes())
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(files) + 1} files, {OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
