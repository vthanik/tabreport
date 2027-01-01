# Groups of rows

Clinical tables come in blocks: a test, then a visit, then the numbers. There are three ways to print the names of
the blocks:

| You write | What you see |
|---|---|
| `sections="visit"` | A label above the rows of each visit |
| `sections="visit"` and `.section_labels(own_column=True)` | The visit stands in a column of its own, printed once |
| `indent="level"` | The names are rows of the table, and the rows below them are indented |

The rows must already be in order: tabreport does not sort. Only if the rows of a section stand in several places, they
are printed together where the section begins, in the order that they have in the data.

## A label above each block

`sections=` names the column that holds the blocks.

```python
import tabreport as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50"}

tr.Report(demo, row_labels="stat_label", sections="variable").column_labels(arms)
```

The rows below such a label are indented, and there is
[an empty line](#empty-lines) between two sections. With two columns, the first one is the outer section:

```python
vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)

report = tr.Report(vitals, row_labels="stat_label", sections=["param", "visit"])
report.column_labels(arms)
```

## Each name printed once

`.section_labels(own_column=True)` puts the names in columns. Here only the visit has a column, and the test keeps its
label:

```python
report.section_labels(own_column=["visit"]).column_labels(
    {"visit": "Visit", **arms}, row_labels="Statistic"
)
```

If a page ends inside a section, the next page starts with the names again, in PDF, Word and RTF files.

Names in rows are the default, because a long name has the whole line there and the table is narrower. Columns are better
for listings, and for two or more sections with short names, such as "Dose 1" and "Dose 2". If all tables of a study need
columns, write it once in a [theme](house-style.md): `tr.Theme().section_labels(own_column=True)`.

## A listing

A listing has one row for each record. Take the subject as the section, and put its number in a column:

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
    tr.Report(events, sections="subject")
    .section_labels(own_column=True)
    .column_labels(
        {"subject": "Subject", "term": "Term", "start": "Start", "end": "End"}
    )
    .cells(columns="end", when="missing", text="Ongoing")
)
```

To print the subject in every row, for somebody who sorts or filters the table in Excel, leave out `sections=`:

```python
tr.Report(events).column_labels({"subject": "Subject", "term": "Term"})
```

## Levels in one column

In a table of adverse events, a class and its terms share one column. A second column of the
data says how deep each row is: 0, 1 or 2.

```python
ae = tr.data.adverse_events().head(9)

(
    tr.Report(ae, row_labels="term", indent="indent_level")
    .column_labels(arms, row_labels="Class\n  Term")
    .cells(rows={"indent_level": 0}, bold=True)
)
```

## Empty lines

An empty line stands between two sections, and between two blocks of indented rows. You do not have to ask for it.
A section with only one row has the line too, unless its name and its row are the same and print as one line.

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
    tr.Report(two, row_labels="stat_label", sections=["param", "visit"])
    .section_labels(own_column=True)
    .column_labels({"param": "Parameter", "visit": "Visit", **arms})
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
    tr.Report(bp, row_labels="stat_label", pages="sex")
    .title("Diastolic blood pressure at baseline")
    .column_labels({"sex": "Sex", **arms})
    .texts({"F": "Female", "M": "Male"})
)
```

- With several columns, `pages=["region", "sex"]`, the first one changes slowest, and the line reads
  `Region: Europe, Sex: Female`.
- To print the value in the title, write its column in curly brackets: `.title("Blood pressure, {sex}")`. The line above
  the table then leaves it out.
- In Excel each value has a sheet. `.save("bp_{sex}.docx")` writes [one file for each value](files.md#one-file-for-each-value).
