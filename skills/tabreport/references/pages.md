# Pages

`.page()` sets everything about the paper. A second `.page()` changes only what it names. The default is US
Letter, landscape, margins of 1 inch and Courier New with 9 points.

```python
import tabreport as tr

events = tr.data.adverse_events()  # an example data frame of the package
report = (
    tr.Report(
        events,
        columns={
            "term": "System organ class\n  Preferred term",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
    )
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
)
```

## Paper, font and page header

```python
report.page(
    size="a4",
    orientation="portrait",
    margins=0.75,
    font="Arial",
    font_size=8,
    page_header={"left": "Study ABC-123", "right": "Page {page} of {npages}"},
    page_footer={"left": "{program}", "right": "{datetime}"},
)
```

`{page}`, `{npages}`, `{program}`, `{program_path}` and `{datetime}` (UTC) are filled in. For the date alone, write it
with Python: `f"{date.today():%d %B %Y}"`. An RTF file has only
Courier New, Arial and Times New Roman.

## Long tables

Titles, column headers and notes are printed on every page.

| The user wants | Write in `.page()` |
|---|---|
| Groups that stay on one page | `keep_together="soc"`, the column that holds the group. `True` for groups from `.groups()` |
| A break inside a group, with enough rows on both sides | `keep_together="soc", keep_rows={"before": 3, "after": 2}` |
| At most 20 rows on a page | `rows_per_page=20` |
| The heading of the group again on the next page | Automatic with `.groups()`. `repeat_groups=True` for groups made by an indent |
| Your own word in place of `(continued)` | `repeat_groups="(cont.)"` |
| A word below the title from the second page on | `continuation="(continued)"` |

```python
report.page(rows_per_page=14, repeat_groups=True, continuation="(continued)")
```

A table of `tabsummary` keeps its classes or visits together and repeats their headings already. A block that is
longer than the page is divided, and its heading is repeated with `(continued)`.

In Word and RTF files, Word decides where a page ends. `(continued)` and repeated headings need `rows_per_page`
there.

## Wide tables

In this order:

1. A smaller font or margin: `font_size=8`, `margins=0.5`.
2. Columns divided between pages: `panels=2`, or the columns of each page. The first column is repeated, or those
   in `repeat_columns`:

```python
report.page(panels=[["placebo"], ["drug_50", "drug_100"]], repeat_columns=["term"])
```

## Lines and notes

| The user wants | Write in `.page()` |
|---|---|
| A line around every cell, around the table, or none | `lines="grid"`, `"frame"`, `"none"` |
| Other single lines | `lines={"top": "1.5pt solid black", "bottom": "none"}` |
| Notes directly below the table and not at the bottom of the page | `footnote_place="table"` |
| Marks 1, 2, 3 and not a, b, c | `footnote_marks="numbers"` |
| Empty lines around the title or header | `spacing={"header": (0, 1)}` |
| Text for a table without rows | `empty_text="No events reported"` |

## One table for each value

```python
pressure = tr.data.blood_pressure_by_sex().query("visit == 'Baseline' and paramcd == 'DIABP'")
tr.Report(
    pressure, columns={"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"}
).split_by("sex", label="Sex: {sex}")
```

A table of `tabsummary` no longer has the columns of the data. Make one table for each value there, and save them
together: `tr.save(reports, "all.pdf")`.
