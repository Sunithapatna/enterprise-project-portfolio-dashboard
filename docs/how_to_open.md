# Open and refresh the report

You need **Power BI Desktop**, which is free. It runs on Windows only. On a Mac, use the [browser demo](https://sunithapatna.github.io/enterprise-project-portfolio-dashboard/demo/) instead.

## 1. Install Power BI Desktop

Install it from the Microsoft Store (search for "Power BI Desktop") or from Microsoft's Power BI download page. No account or sign-in is needed to open and refresh this report.

## 2. Download the report

Download [`download/PortfolioDashboard.zip`](../download/PortfolioDashboard.zip) (about 100 KB). On the GitHub page, click **Download raw file** (the download icon at the top right of the file view).

## 3. Extract it to C:\

1. Right-click the zip and choose **Extract All…**
2. Type `C:\` as the destination and click **Extract**.
3. Check that you now have `C:\PortfolioDashboard\README.txt` and a `C:\PortfolioDashboard\data` folder with 10 CSV files.

The report looks for its data in `C:\PortfolioDashboard\data\`, so extracting to `C:\` means there is nothing to change.

## 4. Open and refresh

1. Double-click `C:\PortfolioDashboard\PortfolioDashboard.pbip`. It opens in Power BI Desktop.
2. On the **Home** ribbon, click **Refresh**. Loading takes a few seconds.
3. Use the tabs at the bottom to move between the four pages, and the **Portfolio** and **Month** slicers at the top right to filter.

With no slicers selected, the overview cards should show **27** active projects, **$62M** budget at completion, CPI **0.98**, SPI **0.98** and **35.0%** of projects Red.

## If you extracted somewhere else

1. In Power BI Desktop, click the small arrow under **Transform data** on the Home ribbon, then **Edit parameters**.
2. Set **DataFolder** to the full path of the `data` folder, for example `D:\Downloads\PortfolioDashboard\data`. The trailing backslash is optional.
3. Click **OK**, then **Apply changes** or **Refresh**.

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| "Could not find a part of the path …\data\dim_portfolio.csv" | The data folder isn't where the report expects | Set DataFolder as described above |
| Cards show "(Blank)" | The data hasn't been loaded yet | Click **Refresh** |
| "This file was created with a newer version" or the report won't open | Power BI Desktop is out of date | Update Power BI Desktop. PBIP files need a recent version (2024 or later) |
| A security prompt about the PBIP format | PBIP was a preview feature in older versions | Turn on **File > Options and settings > Options > Preview features > Power BI Project (.pbip) save option**, or update Power BI Desktop |

## Opening from a clone of the repository

The repository itself contains the same project in [`powerbi/`](../powerbi) and the data in [`data/`](../data). If you clone or download the whole repository, open `powerbi\PortfolioDashboard.pbip` and set DataFolder to the repository's `data` folder.
