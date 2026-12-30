# Page layout

`.page()` sets the page layout: paper, margins, font and page breaks. If you say nothing,
you get US Letter paper, landscape, with margins of 1 inch. The text is **Courier New, 9 points, in
PDF, Word and RTF**. On a screen it is **the system font of the computer, 10 points**. A second
`.page()` changes only what it names.

The pictures on this page show printed pages, without their empty edges.

## Page header and footer

```{.python .pages}
import tabreport as tr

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
every page. `keep_together=` names a column: rows with the same value in it stay on one page. In
this example it is `soc`, which holds the class of each row. `continuation=` marks the pages after
the first.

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
    cannot print `(continued)` there. With `rows_per_page=`, you decide, and it can.

## The heading of a group on the next page

A page can end inside a group. In a PDF, the next page then starts with the heading of that
group and the word `(continued)`. With groups inside groups, all headings that are still open
are printed again. If a page starts with a new group, nothing is repeated.

You get this without asking if the table has headings from `.groups()`, or is a `great_tables`
table with groups:

```{.python .pages}
vitals = tr.data.vital_signs()
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}

(
    tr.Report(vitals, columns={"stat_label": "Statistic", **arms})
    .title("Table 14.3.4", "Vital signs")
    .groups("param", "visit")
)
```

In a table of adverse events, the class and the term often stand in one column, and only the
indent shows which is which. Ask for the headings there with `repeat_groups=True`. The next page
starts with the class, without its numbers:

```{.python .pages}
(
    tr.Report(ae, columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(repeat_groups=True)
)
```

The words after the heading can be your own. This prints `(cont.)`:

```{.python .pages}
(
    tr.Report(ae, columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(rows_per_page=14, repeat_groups="(cont.)")
)
```

| You write | You get |
|---|---|
| nothing | `(continued)` after headings from `.groups()` and `great_tables` |
| `repeat_groups=True` | the same, and also for groups that are made only by an indent |
| `repeat_groups=False` | no heading at the top of the next page |
| a text of your own, for example `repeat_groups="(cont.)"` | the headings, with your text instead of `(continued)` |

!!! note "In Word and RTF"

    In Word and RTF files, this needs `rows_per_page=`, because Word breaks the other pages itself.
    There, `repeat_groups=False` takes away only the words: the heading stays.

## Where a page may end

If you name the column that holds the class, here `keep_together="soc"`, a page ends only between
two classes. If a class does not fit on the rest of the page, it starts on the next one. Only a
class that is longer than a whole page is split.

If the table has headings from `.groups()`, write `keep_together=True`: each group then stays
on one page. It does the same for the groups of a `great_tables` table.

This can leave empty room at the bottom of a page. To fill it, allow a break inside a class:

```{.python .pages}
(
    tr.Report(ae, columns=columns)
    .title("Table 14.3.2", "Adverse events")
    .style(columns="term", indent_by="indent_level")
    .page(keep_together="soc", keep_rows={"before": 3, "after": 2})
)
```

At least 3 rows of the class stay before the break, and at least 2 come after it. So the name of
a class, or its last row, never stands alone on a page. `keep_rows=[3, 2]` is short for the same.

## A set number of rows

`rows_per_page=` starts a new page after so many rows of your data. Every page then ends with
the bottom line of the table, also in Word. Together with `keep_together=`, a page has *at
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

You can also choose the columns of each page. The first column is printed on all pages.

```{.python .pages}
(
    tr.Report(demo.head(9), columns=wide)
    .title("Table 14.1.1", "Demographics")
    .page(panels=[["placebo"], ["drug_50", "drug_100", "Total"]])
)
```

Here the labels stand in two columns, the characteristic and the statistic. With `repeat_columns=`, both are
printed on every page:

```{.python .pages}
two = {"variable": "Characteristic", **wide}

(
    tr.Report(demo.head(9), columns=two)
    .title("Table 14.1.1", "Demographics")
    .page(
        repeat_columns=["variable", "stat_label"],
        panels=[["placebo"], ["drug_50", "drug_100", "Total"]],
    )
)
```

A column that you forget is an error, so nothing gets lost. Notebooks and web pages show the
panels below each other. A Markdown file has no pages, so there it is one table.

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

`spacing=` sets the empty lines above and below a part. This leaves one below the column labels:

```python
small.page(spacing={"header": (0, 1)})
```
