# DAX measures

All 32 measures live in the **Key Measures** table and are grouped into display folders. This page is generated from the model definition by `scripts/build_docs.py`, so it always matches the report. The same definitions are in [`model/measures.dax`](../model/measures.dax).

## Design notes

**Snapshot facts are semi-additive.** `Project Snapshot` holds cumulative earned value figures for each project at each month end. Summing them across months would double count, so the earned value measures find each project's latest snapshot on or before the selected month and add those up across projects:

```dax
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    SUMX (
        VALUES ( Project[project_key] ),
        VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
        RETURN CALCULATE ( SUM ( 'Project Snapshot'[earned_value] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap )
    )
```

Closed projects stop producing snapshots, so their final figures still count in later months. With no month selected the measures report the position as of the latest month (31 October 2026).

**Ratios are calculated from totals, not averaged.** Portfolio CPI is total earned value divided by total actual cost, which weights large projects correctly. `DIVIDE` returns blank instead of an error when the denominator is zero.

**Estimate at completion is calculated per project, then summed**, because each project has its own CPI.

**Rounding and status labels.** CPI and SPI are shown to two decimals (format `0.00`). Wherever a ratio is described in words (the browser demo's card labels, the case study and the training material), it is first rounded to two decimals, half away from zero, and then labelled from the rounded value, so a displayed number and its label can never disagree:

| Rounded value | SPI | CPI |
|---|---|---|
| greater than 1.00 | ahead of schedule | under budget |
| exactly 1.00 | on schedule | on budget |
| less than 1.00 | behind schedule | over budget |
| blank (no planned value or actual cost) | not available | not available |

For example an SPI of 0.995 displays as 1.00 and is labelled on schedule, and 0.9949 displays as 0.99 and is labelled behind schedule. `DIVIDE` returns blank on a zero denominator, so a ratio is never an error. The native Power BI cards show the number only. The policy is implemented in `scripts/reference_measures.py` and `docs/demo/demo.js` and tested with the same cases ([`tests/rounding_cases.json`](../tests/rounding_cases.json)) in pytest and in the browser.

**Health counts use the latest RAG status** with the same as-of logic as the earned value measures.

**Milestones and risks are not related to the Date table.** Milestone measures compare planned dates with `MAX ( 'Date'[date] )`, so selecting a month shows what was due by then.

**Flow facts are additive.** `Budget` holds monthly budget and spend lines, so those measures are plain sums.

## Portfolio

### Projects

Number of distinct projects in the current filter context.

```dax
Projects =
DISTINCTCOUNT ( Project[project_key] )
```

### Active Projects

Projects in the Initiation, Planning or Execution stage (excludes Closed and Cancelled).

```dax
Active Projects =
CALCULATE ( [Projects], Project[lifecycle_stage] IN { "Initiation", "Planning", "Execution" } )
```

### Budget at Completion

Total approved budget (BAC) of the projects in context.

```dax
Budget at Completion =
SUM ( Project[budget_at_completion] )
```

## Earned value

### Planned Value

Planned value (PV) from each project's latest snapshot on or before the selected month, summed across projects.

```dax
Planned Value =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    SUMX (
        VALUES ( Project[project_key] ),
        VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
        RETURN CALCULATE ( SUM ( 'Project Snapshot'[planned_value] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap )
    )
```

### Earned Value

Budget at completion x percent complete, from each project's latest snapshot on or before the selected month.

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

### Actual Cost

Actual cost (AC) from each project's latest snapshot on or before the selected month, summed across projects.

```dax
Actual Cost =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    SUMX (
        VALUES ( Project[project_key] ),
        VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
        RETURN CALCULATE ( SUM ( 'Project Snapshot'[actual_cost] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap )
    )
```

### Cost Variance

Earned value minus actual cost. Negative means more was spent than the work completed was worth.

```dax
Cost Variance =
[Earned Value] - [Actual Cost]
```

### Schedule Variance

Earned value minus planned value. Negative means less work was completed than planned.

```dax
Schedule Variance =
[Earned Value] - [Planned Value]
```

### CPI

Cost performance index: earned value / actual cost. Below 1.00 means over budget for the work done.

```dax
CPI =
DIVIDE ( [Earned Value], [Actual Cost] )
```

### SPI

Schedule performance index: earned value / planned value. Below 1.00 means behind schedule.

```dax
SPI =
DIVIDE ( [Earned Value], [Planned Value] )
```

### Estimate at Completion

Forecast final cost: each project's budget at completion / CPI (budget itself where no cost is recorded yet), summed.

```dax
Estimate at Completion =
SUMX (
    VALUES ( Project[project_key] ),
    VAR bac = CALCULATE ( SUM ( Project[budget_at_completion] ) )
    VAR cpi = [CPI]
    RETURN IF ( ISBLANK ( cpi ) || cpi = 0, bac, bac / cpi )
)
```

### Variance at Completion

Budget at completion minus estimate at completion. Negative means a forecast overrun.

```dax
Variance at Completion =
[Budget at Completion] - [Estimate at Completion]
```

### Percent Complete

Earned value as a share of budget at completion.

```dax
Percent Complete =
DIVIDE ( [Earned Value], [Budget at Completion] )
```

## Health

### Projects Red

Projects whose latest overall RAG status on or before the selected month is Red.

```dax
Projects Red =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    COUNTROWS (
        FILTER (
            VALUES ( Project[project_key] ),
            VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
            RETURN CALCULATE ( SELECTEDVALUE ( 'Project Snapshot'[overall_rag] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap ) = "Red"
        )
    ) + 0
```

### Projects Amber

Projects whose latest overall RAG status on or before the selected month is Amber.

```dax
Projects Amber =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    COUNTROWS (
        FILTER (
            VALUES ( Project[project_key] ),
            VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
            RETURN CALCULATE ( SELECTEDVALUE ( 'Project Snapshot'[overall_rag] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap ) = "Amber"
        )
    ) + 0
```

### Projects Green

Projects whose latest overall RAG status on or before the selected month is Green.

```dax
Projects Green =
VAR maxDate = MAX ( 'Date'[date] )
RETURN
    COUNTROWS (
        FILTER (
            VALUES ( Project[project_key] ),
            VAR lastSnap = CALCULATE ( MAX ( 'Project Snapshot'[snapshot_date] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] <= maxDate )
            RETURN CALCULATE ( SELECTEDVALUE ( 'Project Snapshot'[overall_rag] ), REMOVEFILTERS ( 'Date' ), 'Project Snapshot'[snapshot_date] = lastSnap ) = "Green"
        )
    ) + 0
```

### % Projects Red

Red projects as a share of projects with a RAG status.

```dax
% Projects Red =
DIVIDE ( [Projects Red], [Projects Red] + [Projects Amber] + [Projects Green] )
```

## Budget

### Budget Amount

Sum of monthly budget lines in context (budget phased by month and cost category).

```dax
Budget Amount =
SUM ( Budget[budget_amount] )
```

### Actual Spend

Sum of monthly actual spend lines in context.

```dax
Actual Spend =
SUM ( Budget[actual_amount] )
```

### Budget Variance

Budget amount minus actual spend. Negative means overspent against the phased budget.

```dax
Budget Variance =
[Budget Amount] - [Actual Spend]
```

### Budget Variance %

Budget variance as a share of budget amount.

```dax
Budget Variance % =
DIVIDE ( [Budget Variance], [Budget Amount] )
```

### Actual Spend FYTD

Actual spend for the fiscal year to date (fiscal year ends 31 March).

```dax
Actual Spend FYTD =
TOTALYTD ( [Actual Spend], 'Date'[date], "3/31" )
```

## Schedule

### Milestones Due

Milestones planned on or before the selected month, excluding cancelled milestones.

```dax
Milestones Due =
VAR maxDate = MAX ( 'Date'[date] )
RETURN CALCULATE ( COUNTROWS ( Milestone ), Milestone[planned_date] <= maxDate, Milestone[status] <> "Cancelled" ) + 0
```

### Milestones On Time

Completed milestones finished within 7 days of plan, among milestones due by the selected month.

```dax
Milestones On Time =
VAR maxDate = MAX ( 'Date'[date] )
RETURN CALCULATE ( COUNTROWS ( Milestone ), Milestone[status] = "Complete", Milestone[slip_days] <= 7, Milestone[planned_date] <= maxDate ) + 0
```

### Milestone On-Time %

Completed milestones finished within 7 days of plan, as a share of milestones due by the selected month.

```dax
Milestone On-Time % =
DIVIDE ( [Milestones On Time], [Milestones Due] )
```

### Average Slip (days)

Average days between planned and actual completion for completed milestones.

```dax
Average Slip (days) =
CALCULATE ( AVERAGE ( Milestone[slip_days] ), Milestone[status] = "Complete" )
```

## Risk

### Open Risks

Risks with any status other than Closed.

```dax
Open Risks =
CALCULATE ( COUNTROWS ( Risk ), Risk[status] <> "Closed" ) + 0
```

### High Risks

Open risks with a score (probability x impact) of 15 or more.

```dax
High Risks =
CALCULATE ( COUNTROWS ( Risk ), Risk[status] <> "Closed", Risk[risk_score] >= 15 ) + 0
```

### Risk Exposure

Sum of risk scores of open risks.

```dax
Risk Exposure =
CALCULATE ( SUM ( Risk[risk_score] ), Risk[status] <> "Closed" )
```

## Resources

### Planned FTE

Planned full-time equivalent staff allocated to projects.

```dax
Planned FTE =
SUM ( 'Resource Allocation'[planned_fte] )
```

### Actual FTE

Actual full-time equivalent staff working on projects.

```dax
Actual FTE =
SUM ( 'Resource Allocation'[actual_fte] )
```

### Utilization %

Actual FTE as a share of planned FTE.

```dax
Utilization % =
DIVIDE ( [Actual FTE], [Planned FTE] )
```
