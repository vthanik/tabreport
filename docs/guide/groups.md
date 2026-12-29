# Groups of rows

Clinical tables come in blocks: age, then sex, then race. There are three ways to show them.

## A heading above each group

Name the column that holds the groups. The rows must already be in order.

```python
import tabular_report as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, columns={"stat_label": "Statistic", **arms}).groups("variable")
```

The rows below a heading are indented, and there is an empty line between two groups. Use
`blank_line=False` to take it away. With two columns, the first one is the outer group:

```python
vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)

tr.Report(vitals, columns={"stat_label": "Statistic", **arms}).groups("param", "visit")
```

## Each value printed once

In a listing, the subject stands in its own column and is printed only in the first row.

```python
import pandas as pd

events = pd.DataFrame(
    {
        "subject": ["001-101", "001-101", "001-104"],
        "term": ["Headache", "Nausea", "Application site erythema"],
        "start": ["03JAN2026", "10JAN2026", "05JAN2026"],
        "end": ["04JAN2026", "12JAN2026", None],
    }
)

(
    tr.Report(
        events,
        columns={"subject": "Subject", "term": "Term", "start": "Start", "end": "End"},
    )
    .groups("subject", display="column")
    .style(columns="end", missing="Ongoing")
)
```

## Levels in one column

In a table of adverse events, a class and its terms share one column. A second column of the
data says how deep each row is: 0, 1 or 2.

```python
ae = tr.data.adverse_events().head(9)

(
    tr.Report(ae, columns={"term": "Class\n  Term", **arms})
    .style(columns="term", indent_by="indent_level")
    .style(rows={"row_type": "soc"}, bold=True)
)
```

## Keep a group together on the page

`.page(keep_together="soc")` ends a page only between two classes. See
[Where a page may end](pages.md#where-a-page-may-end).

If a page of a PDF ends inside a group, the next page starts with the heading and "(continued)".
[How to change or stop this](pages.md#the-heading-of-a-group-on-the-next-page).

## One page for each value

[`.split_by()`](../reference/split_by.md) starts a new page for each value of a column, and
prints the value above the table.

```python
bp = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")

(
    tr.Report(bp, columns={"stat_label": "Statistic", **arms})
    .title("Diastolic blood pressure at baseline")
    .split_by("sex", label="Sex: {sex}", big_n={"F": {"placebo": 53, "drug_50": 55}})
)
```

`note=` prints a line below each section. Like the label, it can name columns of your data:
`note="{comment}"`.
