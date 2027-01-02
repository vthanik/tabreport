# Groups of rows

Clinical tables come in row groups: a test, then a visit, then the numbers. There are three ways to print the names
of the row groups:

| You write | What you see |
|---|---|
| `row_groups="visit"` | A name above the rows of each visit |
| `row_groups="visit", layout="tabular"` | The visit stands in a column of its own, printed once |
| `indent="level"` | The names are rows of the table, and the rows below them are indented |

The rows must already be in order: tabreport does not sort. Only if the rows of a group stand in several places, they
are printed together where the group begins, in the order that they have in the data.

## A name above each row group

`row_groups=` names the column that holds the row groups.

```python
import tabreport as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(
    demo, row_labels="stat_label", row_groups="variable", columns=list(arms)
).column_headers(arms)
```

The rows below such a name are indented, and there is
[an empty line](#empty-lines) between two row groups. With two columns in `row_groups=`, the first one is the outer row group:

```python
vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)

tr.Report(
    vitals,
    row_labels="stat_label",
    row_groups=["param", "visit"],
    columns=list(arms),
).column_headers(arms)
```

## Each name printed once

`layout="tabular"` puts the names in columns. Here only the visit has a column, and the test keeps its
row:

```python
(
    tr.Report(
        vitals,
        row_labels="stat_label",
        row_groups=["param", "visit"],
        layout={"visit": "tabular"},
        columns=["placebo", "drug_50"],
    )
    .column_headers({"visit": "Visit", **arms})
    .row_labels(header="Statistic")
)
```

If a page ends inside a row group, the next page starts with the names again, in PDF, Word and RTF files.

Names in rows are the default, because a long name has the whole line there and the table is narrower. Columns are better
for listings, and for two or more row groups with short names, such as "Dose 1" and "Dose 2".

## A listing

A listing has one row for each record. Take the subject as the row group, and put its number in a column:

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
    tr.Report(events, row_groups="subject", layout="tabular")
    .column_headers(
        {"subject": "Subject", "term": "Term", "start": "Start", "end": "End"}
    )
    .cells(columns="end", when="missing", text="Ongoing")
)
```

To print the subject in every row, for somebody who sorts or filters the table in Excel, leave out `row_groups=`:

```python
tr.Report(events, columns=["subject", "term"]).column_headers(
    {"subject": "Subject", "term": "Term"}
)
```

## Levels in one column

In a table of adverse events, a class and its terms share one column. A second column of the
data says how deep each row is: 0, 1 or 2.

```python
ae = tr.data.adverse_events().head(9)

(
    tr.Report(ae, row_labels="term", indent="indent_level", columns=list(arms))
    .column_headers(arms)
    .row_labels(header="Class\n  Term")
    .cells(rows={"indent_level": 0}, bold=True)
)
```

## Empty lines

An empty line stands between two row groups, and between two blocks of indented rows. You do not have to ask for it.
A row group with only one row has the line too, unless its name and its row are the same and print as one line.

| You want | You write |
|---|---|
| No empty lines | `.blank_lines(visible=False)` |
| No empty lines in all your tables | [`tr.Theme().blank_lines(visible=False)`](../reference/own_theme.md) |
| An empty line after each value of a column, and nowhere else | `.blank_lines(after="param")` |

Here the line stands between two tests, and not between two visits. The column `param` does not have to be printed:

```python
two = (
    tr.data.vital_signs()
    .query("visit == ['Baseline', 'Week 8']")
    .iloc[[0, 1, 4, 5, 8, 9, 12, 13]]
)

(
    tr.Report(
        two,
        row_labels="stat_label",
        row_groups=["param", "visit"],
        layout="tabular",
        columns=["placebo", "drug_50"],
    )
    .column_headers({"param": "Parameter", "visit": "Visit", **arms})
    .blank_lines(after="param")
)
```

In a theme for a journal there are [no empty lines](house-style.md#the-look-of-a-journal-article).

## Keep a block together on the page

`.page_breaks(keep_together=True)` never divides a block between two pages. See
[Where a page may end](pages.md#where-a-page-may-end).

## One page for each value

`pages=` starts a new page for each value of a column, and prints the value above the table.

```python
bp = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")

(
    tr.Report(bp, row_labels="stat_label", pages="sex", columns=["placebo", "drug_50"])
    .title("Diastolic blood pressure at baseline")
    .column_headers({"sex": "Sex", **arms})
    .replace_text({"F": "Female", "M": "Male"})
)
```

- With several columns, `pages=["region", "sex"]`, the first one changes slowest, and the line reads
  `Region: Europe, Sex: Female`.
- To print the value in the title, write its column in curly brackets: `.title("Blood pressure, {sex}")`. The line above
  the table then leaves it out.
- In Excel each value has a sheet. `.save("bp_{sex}.docx")` writes [one file for each value](files.md#one-file-for-each-value).
