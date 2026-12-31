# Pages

The default is US Letter, landscape, margins of 1 inch and Courier New with 9 points. A second `.page()` changes only
what it names.

```python
import tabreport as tr

events = tr.data.adverse_events()  # an example data frame of the package
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
report = (
    tr.Report(events, row_labels="term", indent="indent_level")
    .title("Table 14.3.2", "Adverse events")
    .row_labels("System organ class\n  Preferred term")
    .column_headings(arms)
)
```

## Paper, font and page header

```python
(
    report.page(size="a4", orientation="portrait", margins=0.75, fontsize=8)
    .theme(tr.Theme().font("Arial"))
    .page_header(left="Study ABC-123", right="Page {page} of {pages}")
    .page_footer(left="{program}", right="{datetime}")
)
```

`{page}`, `{pages}`, `{program}`, `{program_path}` and `{datetime}` (UTC) are filled in. For the date alone, write it
with Python: `f"{date.today():%d %B %Y}"`. A list gives several lines. An RTF file has only
Courier New, Arial and Times New Roman.

## Long tables

Titles, column headings and footnotes are printed on every page.

| The user wants | Write |
|---|---|
| Sections, or a row with its indented rows, that stay on one page | `.page_breaks(keep_together=True)` |
| Rows with the same value that stay together | `.page_breaks(keep_together="subject")` |
| The heading of the block again on the next page | Automatic in a PDF, with `(continued)` |
| Your own word in place of `(continued)` | `.texts({"(continued)": "(cont.)"})` |

A block that is longer than the page is divided. In Word and RTF files, Word decides where a page ends, so `(continued)`
is not printed there.

## Wide tables

A table that is wider than the paper goes on on the next page, with its row labels repeated. The font never shrinks by
itself. To change that, in this order:

1. A smaller font or margin: `.page(fontsize=8)`, `.page(margins=0.5)`.
2. The columns of each page:

```python
report.page_breaks(column_groups=[["placebo"], ["drug_50", "drug_100"]])
```

The row labels are on every page. `repeat_columns=` names all columns that are repeated.

## Lines

| The user wants | Write |
|---|---|
| A line around every cell, or around the table | `.borders("all")`, `.borders("around")` |
| No lines | `.borders(visible=False)` |
| Other single lines | `.borders("below table", linewidth=1.5, color="navy")` |

## One table for each value

`pages=` starts a new page for each value of a column and prints the value above the table. The heading of that column names
it:

```python
pressure = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")
(
    tr.Report(pressure, row_labels="stat_label", pages="sex")
    .column_headings(
        {"sex": "Sex", "placebo": "Placebo", "drug_50": "Drug 50"},
        n={
            ("F", "Placebo"): 53,
            ("F", "Drug 50"): 55,
            ("M", "Placebo"): 33,
            ("M", "Drug 50"): 41,
        },
    )
    .texts({"F": "Female", "M": "Male"})
)
```

`.title("Blood pressure, {sex}")` prints the value in the title. In Excel each value has a sheet. In a table of
`tabsummary`, `pages=` is an argument of the table itself, and N is counted again for each page.
