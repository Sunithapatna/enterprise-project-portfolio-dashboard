# Business requirements

> Fictional scenario written for this portfolio project. The organization, people and figures are invented, and the data is synthetic.

## Background

A mid-sized organization runs about 40 change projects across five portfolios (Digital Services, Data & Analytics, Operations Excellence, Risk & Compliance and Infrastructure). Each project manager reports status in a monthly spreadsheet. The Portfolio Management Office (PMO) spends several days each month consolidating them. Executives get a static slide deck that is out of date by the time it is presented, and it can't answer follow-up questions such as "which programs are driving the overrun?"

## Objective

Give the executive committee and the PMO one trusted, interactive view of portfolio health, financial performance, schedule delivery and risk. It should be refreshed from the monthly project data with no manual consolidation.

## Stakeholders and their questions

| Stakeholder | Key questions |
|---|---|
| Executive committee | How healthy is the portfolio overall? Are we on budget and on schedule? Which portfolios need attention? |
| Portfolio and program managers | Which projects are over budget or behind schedule, and by how much? What is the forecast at completion? |
| Finance | How does monthly spend compare with the phased budget? Where is money going by cost category? |
| PMO | Are milestones being delivered on time? Where are the slips? |
| Risk and resourcing leads | What are the open and high risks, and in which categories? Are projects staffed as planned? |

## Functional requirements

| ID | Requirement | Where it is met |
|---|---|---|
| FR-01 | Show active project count, total budget, CPI, SPI and share of projects rated Red on one page | Overview page cards |
| FR-02 | Show the latest overall RAG status by portfolio | Overview: project health by portfolio |
| FR-03 | Show cost and schedule performance (CPI, SPI) over time | Overview: CPI and SPI trend |
| FR-04 | List projects with % complete, CPI, SPI and variance at completion, with the worst performers easy to find | Overview: project performance table, sorted by CPI |
| FR-05 | Compare monthly budget with actual spend, and break spend down by cost category | Financial performance page |
| FR-06 | Forecast estimate at completion and variance at completion, by program | Financial performance page |
| FR-07 | Report milestones due, on time (within 7 days of plan), on-time rate and average slip | Schedule and milestones page |
| FR-08 | Provide a milestone register showing the largest slips first | Schedule and milestones page |
| FR-09 | Report open risks, high risks (score 15 or more) and total exposure, by category, with a risk register | Risks and resources page |
| FR-10 | Compare planned and actual staffing (FTE) by role, with utilization | Risks and resources page |
| FR-11 | Filter every page by portfolio and by reporting month ("as of" view) | Portfolio and Month slicers on every page |
| FR-12 | Show figures as of any past month without double counting cumulative values | Semi-additive earned value measures ([DAX notes](dax_measures.md#design-notes)) |

## Non-functional requirements

| ID | Requirement | How it is met |
|---|---|---|
| NFR-01 | Data is checked before it reaches the report | 22-check data quality gate; the build fails below a score of 100 |
| NFR-02 | Every figure is traceable and reproducible | Fixed-seed data generator; measures re-calculated independently in Python and tested |
| NFR-03 | The report definition is version-controlled and reviewable | Power BI Project (PBIP) format: TMDL model and PBIR report as text files in Git |
| NFR-04 | No paid licences, gateways or cloud services | Power BI Desktop (free) with local CSV files; browser demo on GitHub Pages |
| NFR-05 | Accessible and readable | Plain-language labels, consistent number formats, RAG shown with labels and not only color |
| NFR-06 | No confidential or personal data | Synthetic data only; automated test scans for email addresses and phone numbers |

## Key definitions

| Term | Definition |
|---|---|
| Budget at completion (BAC) | Approved total budget for a project |
| Planned value (PV) | Budgeted cost of the work scheduled to date |
| Earned value (EV) | Budgeted cost of the work actually completed (BAC × % complete) |
| Actual cost (AC) | Cost incurred to date |
| CPI | EV / AC. Below 1.00 means the work done has cost more than planned |
| SPI | EV / PV. Below 1.00 means less work has been done than planned |
| Estimate at completion (EAC) | BAC / CPI per project: the forecast final cost if current cost efficiency continues |
| Variance at completion (VAC) | BAC − EAC. Negative means a forecast overrun |
| RAG status | Schedule is Green when SPI ≥ 0.95, Amber when ≥ 0.88, else Red. Cost is Green when CPI ≥ 0.95, Amber when ≥ 0.90, else Red. Overall is Red if schedule or cost is Red, Amber if any of schedule, cost or scope is Amber, else Green |
| On-time milestone | Completed within 7 days of its planned date |
| Risk score | Probability (1 to 5) × impact (1 to 5). High risk = 15 or more |

## Out of scope

Row-level security, scheduled refresh in the Power BI Service, write-back and integration with a live project system. These would be the next steps in a real deployment, and they are described under future enhancements in the [README](../README.md#future-enhancements).
