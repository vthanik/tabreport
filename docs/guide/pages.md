# Paper and page breaks

`.page()` is about the paper. If you say nothing, it is US Letter, landscape, with margins of
1 inch and Courier New in 10 points. A second `.page()` changes only what it names.

The pictures on this page show printed pages, without their empty edges.

## Page header and footer

```{.python .pages}
import tabular_report as tr

ae = tr.data.adverse_events()
columns = {
    "term": "Class\n  Term",
    "placebo": "Placebo",
    "drug_50": "Drug 50",
    "drug_100": "Drug 100",
}

report = (
    tr.Report(ae.head(14), columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(
        page_header={"left": "Study ABC-123", "right": "Page {page} of {npages}"},
        page_footer={"left": "Draft", "right": "{datetime}"},
    )
)
report
```

Each has a left side, a centre and a right side. A list gives several lines. `{page}` prints
the number of the page and `{npages}` the number of all pages. [Words in curly
brackets](placeholders.md) explains all such words.

## A table that is too long

It goes on over several pages by itself. Titles, column headers and notes are printed on
every page. `keep_together=` names the column of the groups that belong together, and
`continuation=` marks the pages after the first.

```{.python .pages}
(
    tr.Report(ae, columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(keep_together="soc", continuation="(continued)")
)
```

!!! note "Word breaks its own pages"

    In Word and RTF files, Word decides where a page ends. It follows `keep_together=`, but it
    cannot print "(continued)" there. With `rows_per_page=`, you decide, and it can.

## Where a page may end

With `keep_together="soc"` alone, a page can end inside a class, but never after its first or
second row, and never before its last row. `keep_rows=` changes that:

| You write | A page can end |
|---|---|
| `keep_rows="all"` | only before or after a class. A class that is longer than a page is still split |
| `keep_rows=(3, 2)` | inside a class, if 3 of its rows stay before the break and 2 follow. This is the rule without `keep_rows=` |

```{.python .skip}
report.page(keep_together="soc", keep_rows="all")
```

## A set number of rows

`rows_per_page=` starts a new page after so many rows of your data. Every page then ends with
the bottom line of the table, also in Word. Together with `keep_rows="all"`, a page has *at
most* so many rows, and a group that does not fit moves to the next page.

```{.python .pages}
(
    tr.Report(ae.head(19), columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(rows_per_page=12, continuation="(continued)")
)
```

If the rows do not fit on the paper, the page is broken earlier, as always.

## A table that is too wide

You get a warning when a table does not fit, even with its text wrapped. You can then:

1. Use a smaller font: `.page(font_size=8)`.
2. Use smaller margins: `.page(margins=0.5)`.
3. Split the columns over two pages: `.page(panels=2)`. The first column is printed on both.

```{.python .pages}
demo = tr.data.demographics()
wide = {"stat_label": "Statistic", **dict(list(columns.items())[1:]), "Total": "Total"}

(
    tr.Report(demo, columns=wide)
    .title("Table 14.1.1", "Demographics")
    .groups("variable")
    .page(panels=2, continuation="(continued)")
)
```

You can also choose the columns of each page. `repeat_columns=` names those that are printed on
all pages. Without it, that is the first column.

```{.python .pages}
(
    tr.Report(demo.head(9), columns=wide)
    .title("Table 14.1.1", "Demographics")
    .page(panels=[["placebo"], ["drug_50", "drug_100", "Total"]])
)
```

A column that you forget is an error, so nothing gets lost.

## Lines and stripes

`lines=` is `"default"`, `"grid"`, `"frame"` or `"none"`, or a dictionary that changes
single lines.

```python
small = tr.Report(demo.head(5), columns=wide)

small.page(lines={"top": "1.5pt solid seagreen", "bottom": "1.5pt solid seagreen"})
```

```python
small.page(lines="grid")
```

```python
small.page(stripe="honeydew", font="Arial", font_size=9)
```

## Place and height

A table that is not as wide as the page stands in the centre. `place="left"` moves it.
`row_height=` is the least height of a row, in points:

```python
small.page(place="left", row_height=20).style(valign="middle")
```
