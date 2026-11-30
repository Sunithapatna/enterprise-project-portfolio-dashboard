# Power Query (M)

Every table is loaded from a CSV file in the folder named by the **DataFolder** text parameter (default `C:\PortfolioDashboard\data\`). There is no gateway, database or paid connector; the report refreshes entirely from local files.

## Steps applied to every table

| Step | What it does | Why |
|---|---|---|
| `Folder` | Adds a trailing backslash to DataFolder if it is missing | People often paste a folder path without one |
| `Source` | Reads the CSV as UTF-8 with standard quoting | Names with commas or accents load correctly |
| `Promoted` | Uses the first row as column names | |
| `BlanksAsNull` | Turns empty strings into null | Dates that have not happened yet (for example `actual_date`) become blank instead of failing type conversion |
| `Typed` | Sets every column type explicitly, with culture en-US | Dates and decimals parse the same on any PC, whatever its regional settings |

Automatic type detection and relationship detection are turned off in the model settings, so nothing is guessed.

## Changing the data folder

In Power BI Desktop: **Home > Transform data (small arrow) > Edit parameters**, set **DataFolder**, then **Refresh**.

## Query for each table

All queries follow the same pattern; only the file name and column types differ. Full text is also in [`model/power_query.m`](../model/power_query.m).

### Portfolio

Source file: `data/dim_portfolio.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "dim_portfolio.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"portfolio_key", Int64.Type},
            {"portfolio_name", type text},
            {"portfolio_owner", type text}
        }, "en-US")
in
    Typed
```

### Program

Source file: `data/dim_program.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "dim_program.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"program_key", Int64.Type},
            {"program_name", type text},
            {"portfolio_key", Int64.Type}
        }, "en-US")
in
    Typed
```

### Department

Source file: `data/dim_department.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "dim_department.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"department_key", Int64.Type},
            {"department_name", type text}
        }, "en-US")
in
    Typed
```

### Project

Source file: `data/dim_project.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "dim_project.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"project_key", Int64.Type},
            {"project_id", type text},
            {"project_name", type text},
            {"program_key", Int64.Type},
            {"sponsor_department_key", Int64.Type},
            {"project_manager", type text},
            {"sponsor", type text},
            {"methodology", type text},
            {"priority", type text},
            {"strategic_objective", type text},
            {"planned_start", type date},
            {"planned_finish", type date},
            {"budget_at_completion", type number},
            {"lifecycle_stage", type text},
            {"is_cancelled", Int64.Type}
        }, "en-US")
in
    Typed
```

### Date

Source file: `data/dim_date.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "dim_date.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"date", type date},
            {"month_start", type date},
            {"year", Int64.Type},
            {"month_number", Int64.Type},
            {"month_name", type text},
            {"year_month", type text},
            {"quarter", type text},
            {"fiscal_year", type text}
        }, "en-US")
in
    Typed
```

### Project Snapshot

Source file: `data/fact_project_snapshot.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "fact_project_snapshot.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"snapshot_date", type date},
            {"project_key", Int64.Type},
            {"percent_complete", type number},
            {"planned_value", type number},
            {"earned_value", type number},
            {"actual_cost", type number},
            {"cost_variance", type number},
            {"schedule_variance", type number},
            {"schedule_rag", type text},
            {"cost_rag", type text},
            {"scope_rag", type text},
            {"overall_rag", type text},
            {"lifecycle_stage", type text}
        }, "en-US")
in
    Typed
```

### Budget

Source file: `data/fact_budget.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "fact_budget.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"month_end", type date},
            {"project_key", Int64.Type},
            {"cost_category", type text},
            {"budget_amount", type number},
            {"actual_amount", type number}
        }, "en-US")
in
    Typed
```

### Milestone

Source file: `data/fact_milestone.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "fact_milestone.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"milestone_id", type text},
            {"project_key", Int64.Type},
            {"milestone_name", type text},
            {"planned_date", type date},
            {"forecast_date", type date},
            {"actual_date", type date},
            {"slip_days", Int64.Type},
            {"status", type text}
        }, "en-US")
in
    Typed
```

### Risk

Source file: `data/fact_risk.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "fact_risk.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"risk_id", type text},
            {"project_key", Int64.Type},
            {"category", type text},
            {"probability", Int64.Type},
            {"impact", Int64.Type},
            {"risk_score", Int64.Type},
            {"raised_date", type date},
            {"status", type text},
            {"owner", type text}
        }, "en-US")
in
    Typed
```

### Resource Allocation

Source file: `data/fact_resource_allocation.csv`

```powerquery
let
    // Accept the folder with or without a trailing backslash
    Folder = if Text.EndsWith(DataFolder, "\") then DataFolder else DataFolder & "\",
    Source = Csv.Document(File.Contents(Folder & "fact_resource_allocation.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings (for example an actual_date that has not happened yet) become null
    BlanksAsNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    // Explicit types with a fixed culture, so dates and decimals load the same on any PC
    Typed = Table.TransformColumnTypes(BlanksAsNull, {
            {"project_key", Int64.Type},
            {"role", type text},
            {"planned_fte", type number},
            {"actual_fte", type number}
        }, "en-US")
in
    Typed
```
