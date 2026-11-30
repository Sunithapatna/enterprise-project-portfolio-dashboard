# Testing and validation

Every number in this project is checked in four independent ways. The automated checks run in GitHub Actions on every push ([workflow](../.github/workflows/ci.yml)).

| Layer | What is checked | How | Result |
|---|---|---|---|
| 1. Source data | 22 data quality rules on the 10 CSV files | [Automated Data Quality Framework](https://github.com/Sunithapatna/automated-data-quality-framework), [suite](../quality/portfolio_data_quality.yaml) | 22 of 22 passed, score 100.0 ([report](https://sunithapatna.github.io/enterprise-project-portfolio-dashboard/data-quality/)) |
| 2. Report definition | Every report JSON file conforms to Microsoft's published Power BI schemas | [`scripts/validate_pbip.py`](../scripts/validate_pbip.py) against [microsoft/json-schemas](https://github.com/microsoft/json-schemas) | 58 files, 0 errors |
| 3. Measures | Headline values re-calculated independently in Python (pandas) and compared with the values seen in Power BI | [`scripts/reference_measures.py`](../scripts/reference_measures.py), [`tests/test_dashboard.py`](../tests/test_dashboard.py) | 37 tests passed |
| 4. Browser demo | The JavaScript re-implementation returns the same values as the Python reference, every CPI and SPI label agrees with the number displayed under all 138 filter combinations, and the page renders on first load in a fresh browser | [`scripts/check_demo.js`](../scripts/check_demo.js) in headless Chromium | 78 values across 3 scenarios, 0 differences; 368 checks in total, 0 problems |

## Manual verification in Power BI Desktop

The report was opened in Power BI Desktop on Windows on 29 November 2026, refreshed from the CSV files, and every card on all four pages was compared with the Python reference. With no slicers selected:

| Page | Card | Power BI Desktop | Python reference |
|---|---|---|---|
| Overview | Active Projects | 27 | 27 |
| Overview | Budget at Completion | $62M | $62,100,000 |
| Overview | CPI | 0.98 | 0.9761 |
| Overview | SPI | 0.98 | 0.9767 |
| Overview | % Projects Red | 35.0% | 0.35 (14 of 40) |
| Financial | Budget Amount | $46M | $45,533,945 |
| Financial | Actual Spend | $46M | $46,164,782 |
| Financial | Budget Variance % | -1.4% | -0.0139 |
| Financial | Estimate at Completion | $64M | $63,970,697 |
| Financial | Variance at Completion | ($2M) | −$1,870,697 |
| Schedule | Milestones Due | 180 | 180 |
| Schedule | Milestones On Time | 100 | 100 |
| Schedule | Milestone On-Time % | 55.6% | 0.5556 |
| Schedule | Average Slip (days) | 8.2 | 8.17 |
| Risks | Open Risks | 132 | 132 |
| Risks | High Risks | 30 | 30 |
| Risks | Risk Exposure | 1278 | 1278 |
| Risks | Planned FTE | 202.0 | 202.0 |
| Risks | Utilization % | 93.5% | 0.9348 |

The project performance table total also matched: 72.6% complete, CPI 0.98, SPI 0.98 and variance at completion ($1,870,697).

These figures are pinned in `test_values_verified_in_power_bi_desktop`, so a change to the data or the measure logic that alters what the report shows fails the build.

## Scenarios beyond the default view

[`docs/sample-results/expected_values.json`](sample-results/expected_values.json) records the reference values for three scenarios: the default view, the Digital Services portfolio, and all portfolios as of March 2026. The tests check that this file stays current, and the browser demo is tested against all three. Only the default view was compared by eye in Power BI Desktop.

## Automated tests

| Test | Purpose |
|---|---|
| `test_row_counts` (10 cases) | Each CSV has the documented number of rows |
| `test_csv_headers_match_model` | CSV columns match the model's table definitions exactly |
| `test_snapshots_are_cumulative` | Earned value, actual cost and % complete never decrease month to month |
| `test_no_real_looking_personal_data` | No email addresses or phone numbers in the data |
| `test_four_pages_in_order` | The report has the four expected pages |
| `test_every_field_in_the_report_exists_in_the_model` | Every column and measure used by a visual exists, so no visual can show an error |
| `test_every_measure_is_documented` | All 32 measures have a description |
| `test_no_tenant_or_personal_paths_in_report` | No tenant names, SharePoint or Power BI Service URLs, or personal file paths |
| `test_values_verified_in_power_bi_desktop` | The Python reference reproduces every card value seen in Power BI Desktop |
| `test_expected_values_file_is_current` | Published expected values match the data |
| `test_portfolios_add_up_to_the_total` | Additive measures for the five portfolios sum to the all-portfolio total |
| `test_as_of_month_moves_earned_value_back_in_time` | Selecting an earlier month gives earlier, smaller cumulative figures |
| `test_rounding_and_status_labels_follow_the_policy` (12 cases) | Rounding to two decimals and the ahead / on / behind labels at the boundaries (0.995, 0.99499, 1.005, 1.004999), plus zero, blank, infinity and NaN |
| `test_division_by_zero_is_blank_not_an_error` | A zero denominator gives a blank ratio labelled "not available" |
| `test_displayed_ratio_never_contradicts_its_label` | For every portfolio and several months, the CPI and SPI labels follow the rounded value |
| `test_published_data_quality_report_is_a_clean_complete_run` | The published data quality report shows 22 of 22 passed, 0 errors, no machine-specific paths and working navigation |
| `test_demo_assets_are_versioned_by_content` | The demo page loads data.js and demo.js with content-hash URLs, so cached files can never be mixed |

## Rounding and labels

CPI and SPI are rounded to two decimals, half away from zero, before they are described in words, so a displayed 1.00 is labelled "on schedule" or "on budget", never "behind schedule". The full policy is in [DAX measures](dax_measures.md#design-notes). The same boundary cases ([`tests/rounding_cases.json`](../tests/rounding_cases.json)) are tested in Python and in the browser.

## First-load rendering of the browser demo

An audit observed empty charts on a first visit that came right after a reload. The only way this could be reproduced was a failed request for `data.js`, which can happen for a moment while GitHub Pages deploys, or when a cached copy of one file is mixed with a newer copy of another. Normal loads, a 3-second delay on the data file, 6x CPU throttling and a hidden layout at load all rendered correctly. The fix:

- `data.js` and `demo.js` are loaded with content-hash URLs (`?v=…`), written by `scripts/export_demo_data.py`, so a browser or CDN can never combine files from different versions
- if the data file is missing, the page retries up to three times with a fresh URL and otherwise shows a visible message instead of empty charts
- each page's visuals are drawn independently, so one failure cannot blank the page, and charts redraw when the content width changes

`scripts/check_demo.js` loads the demo in a fresh browser with an empty cache, and again with the first `data.js` request failing, and requires all cards and charts to render. It runs in GitHub Actions on every push.

## Reproducibility

The CI build regenerates the data, the Power BI project and the DAX and Power Query documentation from source, and fails if any file differs from what is committed. What you download is exactly what the scripts produce.

## Run the checks yourself

```bash
pip install -r requirements-dev.txt
pytest -v                                                          # data, report definition and measures
python scripts/reference_measures.py --portfolio "Infrastructure"   # reference values for any filter
pip install "dqf @ git+https://github.com/Sunithapatna/automated-data-quality-framework@v1.0.0"
dqf run --config quality/portfolio_data_quality.yaml --fail-under 100
npm install --no-save playwright && npx playwright install chromium
node scripts/check_demo.js                                         # browser demo values, labels, first load
```

Checking the browser demo needs Node.js and Playwright: `npm install playwright && npx playwright install chromium && node scripts/check_demo.js`.
