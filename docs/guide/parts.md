# The parts of a table

Every part of a printed table has a name, and one step makes it. Most tables need only a few
of them.

{{parts.svg}}

| Part | What it is | How to make it |
|---|---|---|
| Page header | Lines at the top edge of the paper, on every page | [`.page_header()`](pages.md#page-header-and-footer) |
| Title | One or more lines above the table | [`.title()`](notes.md) |
| Page label | The value this page is about. Each value starts a new page | [`pages=`](groups.md#one-page-for-each-value) |
| Header over several columns | One text above the headers of several columns | [`.column_headers()`](labels.md) |
| Column header | The name of a column, as the reader sees it | [`.column_headers()`](columns.md) |
| Number of subjects | How many people are in this column | [`.column_headers(n=)`](labels.md#the-number-of-subjects) |
| Row group | The name of rows that belong together, on a line above them | [`row_groups=`](groups.md) |
| Row labels | The first column, which says what each row is | [`row_labels=`](columns.md) and `.row_labels()` |
| Cells | Your data. Bold, colours and alignment | [`.cells()`](styling.md) |
| Borders | The lines | [`.borders()`](styling.md#lines) |
| Footnote | A line below the table | [`.add_footnote()`](notes.md) |
| Page footer | Lines at the bottom edge of the paper | [`.page_footer()`](pages.md#page-header-and-footer) |

People who know another package look for other words:

| Here | `great_tables` | What it is |
|---|---|---|
| `.row_labels()` | stub | The texts at the left |
| `.row_labels(header=)` | stubhead | The text above them |
| `.column_headers()` | column headers, spanner | The texts above the numbers |
| `.row_groups()` | row group labels | The line above a group of rows |
| `.cells()` | body | The numbers |

## The code for this table

The page header and footer are only on paper: save the table to see them. This table has a page for each sex, so each
number of subjects says first which page it is for.

```{.python .pages}
import tabreport as tr

pressure = tr.data.blood_pressure_by_sex()
pressure = pressure[pressure["paramcd"] == "SYSBP"]
pressure = pressure[pressure["visit"].isin(["Baseline", "Week 8"])]

subjects = {
    ("F", "Placebo"): 53,
    ("F", "50 mg"): 55,
    ("F", "100 mg"): 35,
    ("M", "Placebo"): 33,
    ("M", "50 mg"): 41,
    ("M", "100 mg"): 37,
}

(
    tr.Report(
        pressure,
        row_labels="stat_label",
        row_groups="visit",
        pages="sex",
        columns=["placebo", "drug_50", "drug_100"],
    )
    .title("Table 14.3.7", "Systolic Blood Pressure (mmHg)")
    .column_headers(
        {
            "sex": "Sex",
            "placebo": "Placebo",
            "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"},
        },
        n=subjects,
    )
    .row_labels(header="Statistic")
    .cells(rows="Mean (SD)", bold=True)
    .add_footnote("SD = standard deviation.")
    .page_header(left="Study ABC-123", right="Page {page} of {pages}")
    .page_footer(left="Draft")
)
```
