# Enterprise Project Portfolio Management Dashboard

A four-page Power BI report that gives executives and a PMO one view of portfolio health, earned value, budget, milestones, risks and staffing across 40 projects. It is built as a version-controlled Power BI Project (PBIP) on a star schema with 32 DAX measures. The data passes an automated quality gate before it loads, and every headline number is verified against an independent calculation.

![CI](https://github.com/Sunithapatna/enterprise-project-portfolio-dashboard/actions/workflows/ci.yml/badge.svg)
![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%C2%B7%20TMDL%20%C2%B7%20PBIR-F2C811?logo=powerbi&logoColor=black)
![DAX](https://img.shields.io/badge/DAX-32%20measures-1E3A66)
![Status](https://img.shields.io/badge/status-working%20solution-15803D)
![License](https://img.shields.io/badge/license-MIT-0F766E)

**[Interactive browser demo](https://sunithapatna.github.io/enterprise-project-portfolio-dashboard/demo/)** · [Download the Power BI report](download/PortfolioDashboard.zip) · [How to open it](docs/how_to_open.md) · [DAX measures](docs/dax_measures.md) · [Data model](docs/data_model.md)

> **Independent portfolio project with synthetic data.** Every organization, person, project and figure is fictional and was generated for this repository. No employer or client data, code, documentation or business rules are used. This project is separate from my professional employment experience.

![Portfolio executive overview in Power BI Desktop](screenshots/01-overview.png)

---

## Executive summary

Portfolio reporting often means a PMO consolidating dozens of status spreadsheets into a slide deck that is out of date by the time it is presented. This project replaces that with a refreshable Power BI report on a properly modelled data set. It answers the questions an executive committee actually asks: are we on budget and on schedule, which portfolios and programs need attention, what will we spend by the end, are milestones landing, and where are the risks.

The emphasis is on **trustworthy numbers**. Earned value figures are cumulative, so they are handled with semi-additive "as of" DAX measures that never double count. The source data passes a 22-check quality gate built with my [Automated Data Quality & Reconciliation Framework](https://github.com/Sunithapatna/automated-data-quality-framework). Every card on every page was checked in Power BI Desktop against an independent Python calculation.

## Business problem and objectives

A fictional organization runs about 40 change projects across five portfolios. The full scenario is in the [business requirements](docs/business_requirements.md). The goals were to:

- show portfolio health, cost and schedule performance on one page, with drill-down by portfolio and month
- forecast cost at completion and show which programs drive any overrun
- track milestone delivery, risk exposure and staffing against plan
- make the report refreshable from monthly data with no manual consolidation
- make every figure reproducible and testable

## Report pages

| Page | Cards | Visuals |
|---|---|---|
| **Portfolio executive overview** | Active projects, budget at completion, CPI, SPI, % projects Red | Health (RAG) by portfolio · CPI and SPI trend · project performance table |
| **Financial performance** | Budget, actual spend, budget variance %, estimate at completion, variance at completion | Budget against actual by month · spend by cost category · variance at completion by program |
| **Schedule and milestones** | Milestones due, on time, on-time %, average slip, SPI | Average slip by portfolio · milestone register |
| **Risks and resources** | Open risks, high risks, risk exposure, planned FTE, utilization % | Open risks by category · planned against actual FTE by role · risk register |

Every page has **Portfolio** and **Month** slicers. Choosing a month shows the position *as of* that month, and visuals cross-filter each other.

<table>
<tr><td><img src="screenshots/02-financials.png" alt="Financial performance page"></td><td><img src="screenshots/03-schedule.png" alt="Schedule and milestones page"></td></tr>
<tr><td align="center"><sub>Financial performance</sub></td><td align="center"><sub>Schedule and milestones</sub></td></tr>
<tr><td><img src="screenshots/04-risks.png" alt="Risks and resources page"></td><td><img src="screenshots/browser-demo.png" alt="Browser demo"></td></tr>
<tr><td align="center"><sub>Risks and resources</sub></td><td align="center"><sub>Browser demo (GitHub Pages)</sub></td></tr>
</table>

Report screenshots were taken in Power BI Desktop. The browser demo screenshot is the GitHub Pages version.

## Architecture

![Solution architecture](docs/images/architecture.svg)

| Step | What happens | Where |
|---|---|---|
| 1. Synthetic data | A Python generator with a fixed seed creates 22 months of project history | [`scripts/generate_data.py`](scripts/generate_data.py) |
| 2. CSV star schema | 10 files: 5 facts and 5 dimensions | [`data/`](data) · [data dictionary](docs/data_dictionary.md) |
| 3. Data quality gate | 22 checks: uniqueness, completeness, types, referential integrity, accepted values, business rules | [`quality/`](quality) · [report](https://sunithapatna.github.io/enterprise-project-portfolio-dashboard/data-quality/) |
| 4. Power Query | Typed, culture-safe CSV load; a DataFolder parameter makes the source portable | [Power Query](docs/power_query.md) |
| 5. Semantic model | TMDL star schema, 10 one-to-many relationships, 32 measures with descriptions | [Data model](docs/data_model.md) · [DAX](docs/dax_measures.md) |
| 6. Report | PBIR report, 4 pages, custom theme | [`powerbi/`](powerbi) |

The Power BI project is generated by a script ([`scripts/build_pbip.py`](scripts/build_pbip.py)). The model, measures and every visual are therefore defined in reviewable code, and the CI build proves the committed files match it.

## Data model

![Star schema](docs/images/star-schema.svg)

Five fact tables share a conformed Project dimension, which rolls up to Program and Portfolio. The **Project Snapshot** fact is a periodic snapshot of cumulative earned value, so its measures take each project's latest snapshot on or before the selected month instead of summing:

```dax
Earned Value =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    SUMX (
        VALUES ( Project[project_key] ),
        VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
        RETURN CALCULATE ( SUM ( 'Project Snapshot'[earned_value] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap )
    )
```

Ratios such as CPI are calculated from totals (total EV / total AC), not averaged. Where a ratio is described in words, it is rounded to two decimals first, so 1.00 always reads "on schedule" or "on budget" (greater than 1.00 is ahead of schedule or under budget, less than 1.00 is behind or over). Estimate at completion is calculated per project and then summed. The reasoning behind each measure is in [DAX measures](docs/dax_measures.md).

## Technology stack

Power BI Desktop · Power BI Project (PBIP) with TMDL semantic model and PBIR report · DAX · Power Query (M) · Python (pandas) · Automated Data Quality Framework (DuckDB) · pytest · GitHub Actions · HTML, CSS and JavaScript for the browser demo (no libraries)

## Verified results

The report was opened and refreshed in Power BI Desktop on 29 November 2026. Every card on all four pages matched the independent Python calculation. With no slicers selected:

| Measure | Value | | Measure | Value |
|---|---:|---|---|---:|
| Active projects | 27 | | Milestones due | 180 |
| Budget at completion | $62.1M | | Milestones on time | 100 (55.6%) |
| CPI | 0.98 | | Average slip | 8.2 days |
| SPI | 0.98 | | Open risks | 132 (30 high) |
| % projects Red | 35.0% | | Risk exposure | 1,278 |
| Estimate at completion | $64.0M | | Planned FTE | 202.0 |
| Variance at completion | −$1.87M | | Utilization | 93.5% |

These describe the **synthetic** portfolio. They show that the report calculates correctly, not any real-world business outcome.

| Check | Result |
|---|---|
| Data quality gate | 22 of 22 checks passed, score 100.0 |
| Report JSON against Microsoft's Power BI schemas | 58 files, 0 errors |
| Automated tests (data, report definition, measure values, rounding policy) | 37 passed |
| Browser demo against the Python reference | 78 values across 3 scenarios, 0 differences |
| Browser demo labels and first-load rendering | CPI and SPI labels match the displayed value under all 138 filter combinations; renders in a fresh browser and when the data file fails once |

Full detail, including the card-by-card comparison, is in [testing and validation](docs/testing_and_validation.md).

## Open the report

1. Install **Power BI Desktop** (free, Windows).
2. Download [`download/PortfolioDashboard.zip`](download/PortfolioDashboard.zip) and extract it to `C:\`.
3. Double-click `C:\PortfolioDashboard\PortfolioDashboard.pbip`, then click **Refresh**.

Extracted somewhere else? Set the **DataFolder** parameter (Home > Transform data > Edit parameters). Step-by-step instructions and troubleshooting are in [how to open the report](docs/how_to_open.md). No Windows PC? Use the [browser demo](https://sunithapatna.github.io/enterprise-project-portfolio-dashboard/demo/).

## Rebuild from source

```bash
pip install -r requirements-dev.txt
python scripts/generate_data.py      # synthetic CSV files (deterministic)
python scripts/build_pbip.py         # Power BI project in powerbi/
python scripts/build_docs.py         # DAX and Power Query reference
python scripts/export_demo_data.py   # data for the browser demo
python scripts/package_report.py     # download/PortfolioDashboard.zip
pytest -v
node scripts/check_demo.js           # browser demo (needs Playwright)
```

## Repository structure

```
data/                    synthetic CSV star schema (10 files)
powerbi/                 Power BI project: .pbip, TMDL semantic model, PBIR report
download/                PortfolioDashboard.zip, ready to open in Power BI Desktop
model/                   measures.dax and power_query.m (generated reference)
quality/                 data quality suite for the Automated Data Quality Framework
scripts/                 data generator, PBIP builder, docs, demo export, validation
tests/                   pytest suite
docs/                    requirements, data dictionary, data model, DAX, Power Query, testing
docs/demo/               browser demo (GitHub Pages)
docs/data-quality/       latest data quality report (GitHub Pages)
screenshots/             screenshots taken in Power BI Desktop
```

## Security and privacy

- All data is synthetic and generated from a fixed seed. People's names are random combinations of common first and last names.
- No credentials, connection strings, tenant IDs, workspace URLs or personal file paths. A test fails the build if any appear in the report definition.
- The report reads local CSV files only. It needs no gateway, cloud service or sign-in.

## Known limitations

- This is a **local demonstration**. It has not been published to the Power BI Service, so scheduled refresh, row-level security and sharing are not implemented.
- The Power BI project is generated by a script rather than authored by hand. Layout changes made in Power BI Desktop would need to be carried back into `build_pbip.py` to keep the two in step.
- The overall RAG status follows a simple published rule (see the [definitions](docs/business_requirements.md#key-definitions)). Scope is simulated, and a Red scope rating alone does not turn a project Red.
- Milestone and risk measures are not time-intelligent beyond the "due by the selected month" logic. For example, the risk register shows current status, not status as of a past month.
- The browser demo re-implements the measures in JavaScript for viewers without Power BI. It is tested against the same reference, but it is not Power BI. The ahead / on / behind labels are a demo feature; the native Power BI cards show the number only.

## Future enhancements

- Publish to a Power BI workspace with scheduled refresh and row-level security by portfolio
- Add a what-if parameter for EAC methods (CPI-based, CPI × SPI, management estimate)
- Add risk history to show exposure trends over time
- Add a Fabric lakehouse source as an alternative to CSV files

## License

[MIT](LICENSE) for the code, report definition and documentation. The data is synthetic and free to reuse.

---

Built by **Sunitha Patna** as an independent portfolio project · [Portfolio website](https://sunithapatna.github.io) · [LinkedIn](https://www.linkedin.com/in/sunitha-patna-97051634)
