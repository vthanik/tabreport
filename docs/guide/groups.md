# Groups of rows

Clinical tables come in blocks: a test, then a visit, then the numbers. `display=` says how the
names of the blocks print:

| `display=` | What you see |
|---|---|
| `"row"` | A heading above each group. This is the default |
| `"column"` | The names stay in columns, and each one is printed once |
| `"repeat"` | The names stay in columns, and every row has them |

Adverse events with a class and its terms in one column are a [fourth way](#levels-in-one-column).

## A heading above each group

Name the column that holds the groups. The rows must already be in order.

```python
import tabreport as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, columns={"stat_label": "Statistic", **arms}).groups("variable")
```

The rows below a heading are indented, and there is
[an empty line](#add-a-blank-line) between two groups. With two columns, the first one is the outer group:

```python
vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)

tr.Report(vitals, columns={"stat_label": "Statistic", **arms}).groups("param", "visit")
```

## Each name printed once

The same table as a listing. The test and the visit keep their own columns, so name them in
`columns=` too:

```python
names = {"param": "Parameter", "visit": "Visit", "stat_label": "Statistic"}

tr.Report(vitals, columns={**names, **arms}).groups("param", "visit", display="column")
```

If a page ends inside a group, the next page of a PDF or a notebook starts with the names again.

!!! tip "A long listing in Word or RTF"

    Word turns the pages itself, so in Word and RTF take `display="repeat"` for a long table.

Here is a listing of subjects:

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

## The name in every row

Take `display="repeat"` if somebody will sort or filter the table, or check it with a program:

```python
tr.Report(vitals, columns={**names, **arms}).groups("param", "visit", display="repeat")
```

## Add a blank line

`blank_line=` is a parameter of [`.groups()`](../reference/groups.md). It puts an empty line between
two groups. The column names in this table, such as `"variable"` and `"subject"`, are examples. Write
those of your own data:

| Your table | You write |
|---|---|
| Has headings, `display="row"` | Nothing. The line is there |
| Has headings, but should have no line | `.groups("variable", blank_line=False)` |
| Is a listing, `display="column"` or `"repeat"` | `.groups("subject", display="column", blank_line=True)` |
| Has two levels, and only the outer one gets a line | `.groups("param", "visit", blank_line="param")` |
| Has the names of its groups in its own rows | `.groups("soc", display="column", blank_line=True)`, and leave this column out of `columns=` |

**Only between the outer groups.** Here the line stands between two tests, not between two visits:

```python
two = (
    tr.data.vital_signs()
    .query("visit == ['Baseline', 'Week 8']")
    .iloc[[0, 1, 4, 5, 8, 9, 12, 13]]
)

tr.Report(two, columns={**names, **arms}).groups(
    "param", "visit", display="column", blank_line="param"
)
```

**In a table that has its groups in its own rows**, such as adverse events by class and term. The
example data has a column `soc` with the class of each row. Name such a column in `.groups()`, but not
in `columns=`. Then it does not print, and only makes the empty lines:

```python
ae = tr.data.adverse_events().head(9)

(
    tr.Report(ae, columns={"term": "Class\n  Term", **arms})
    .groups("soc", display="column", blank_line=True)
    .style(columns="term", indent_by="indent_level")
    .style(rows={"row_type": "soc"}, bold=True)
)
```

**Anywhere else.** Make a column that changes its value where you want the line. Here this column is
called `part`, and the line stands after the second row:

```python
some = tr.data.adverse_events().head(5).assign(part=[1, 1, 2, 2, 2])

tr.Report(some, columns={"term": "Term", **arms}).groups(
    "part", display="column", blank_line=True
)
```

The empty line is in PDF, Word, RTF, HTML and notebooks. For more room in all rows, use
`.page(row_height=...)` instead.

## Levels in one column

In a table of adverse events, a class and its terms share one column. A second column of the
data says how deep each row is: 0, 1 or 2.

```python
(
    tr.Report(ae, columns={"term": "Class\n  Term", **arms})
    .style(columns="term", indent_by="indent_level")
    .style(rows={"row_type": "soc"}, bold=True)
)
```

To put an empty line before each class, see [Add a blank line](#add-a-blank-line).

## Keep a group together on the page

To end a page only between two classes, name the column that holds the class, for example
`.page(keep_together="soc")`. See [Where a page may end](pages.md#where-a-page-may-end).

If a page of a PDF ends inside a group, the next page starts with the heading and `(continued)`.
[How to change or stop this](pages.md#the-heading-of-a-group-on-the-next-page).

## One page for each value

[`.split_by()`](../reference/split_by.md) starts a new page for each value of a column, and
prints the value above the table.

```python
bp = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")

(
    tr.Report(bp, columns={"stat_label": "Statistic", **arms})
    .title("Diastolic blood pressure at baseline")
    .split_by("sex", label="Sex: {sex}", show_n={"F": {"placebo": 53, "drug_50": 55}})
)
```

`note=` prints a line below each section. Like the label, it can name columns of your data. If you
have a column `comment`, for example, write `note="{comment}"`.

If you make one table for each value yourself, no column says which value it is. Then
[`.section("Sex: Female")`](../reference/section.md) prints the same line.
