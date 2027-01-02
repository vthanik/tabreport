# Page layout

[`.page()`](../reference/page.md) sets the paper and the size of the text, and
[`.page_breaks()`](../reference/page_breaks.md) says where a table goes on on the next page. If you say nothing,
you get US Letter paper, landscape, with margins of 1 inch and Courier New with 9 points. A second
`.page()` changes only what it names.

The pictures on this page show printed pages, without their empty edges.

```{.python .pages}
import tabreport as tr

ae = tr.data.adverse_events()
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}

(
    tr.Report(ae.head(9), row_labels="term", indent="indent_level", columns=list(arms))
    .title("Table 14.3.2", "Adverse events")
    .column_headers(arms)
    .row_labels(header="Class\n  Term")
    .page(size="a4", orientation="portrait", margins=0.75, fontsize=8)
)
```

`margins=` is one number for all sides, or a list with top, right, bottom and left, in inches. The font belongs to the
[theme](house-style.md).

## Page header and footer

```{.python .pages}
report = (
    tr.Report(ae, row_labels="term", indent="indent_level", columns=list(arms))
    .title("Table 14.3.2", "Adverse events")
    .column_headers(arms)
    .row_labels(header="Class\n  Term")
    .page_header(left="Study ABC-123", right="Page {page} of {pages}")
    .page_footer(left="Draft", right="{datetime}")
)
report
```

Each has a left side, a centre and a right side. A list gives several lines. `{page}` prints
the number of the page and `{pages}` the number of all pages. [Words in curly
brackets](placeholders.md) explains all such words.

## A table that is too long

It goes on over several pages by itself, as in the pictures above:

- Titles, column headers and footnotes are printed on every page, and every page ends with the bottom line of the
  table.
- If a page ends inside a row group or a block of indented rows, the next page starts with its name and
  `(continued)`. If a page starts with a new block, nothing is repeated.
- The name of a row group never stands alone at the bottom of a page. A row group, or a block of indented rows, with four rows or more
  never leaves only one of its rows on a page.

To print another word instead of `(continued)`, or none:

```{.python .pages}
report.replace_text({"(continued)": "(cont.)"})
```

`.replace_text({"(continued)": ""})` prints only the name.

Word and RTF files do the same. What prints once for its rows, such as a subject in a listing, prints again in the first
row of the next page.

!!! note "Changes that you make in Word"

    In these files, each page of such a table is a Word table of its own. If you add lines to one in Word, the lines that
    no longer fit go to an extra page. Change the data in Python and save the file again instead.

    All other tables are one Word table, and Word itself ends their pages.

## Where a page may end

`keep_together=True` ends a page only between two blocks. A block that does not fit on the rest of the page starts
on the next one. Only a block that is longer than a whole page is divided.

```{.python .pages}
report.page_breaks(keep_together=True)
```

A block is a row group, or a row with the indented rows below it. In a table without row groups and without an indent, name
the column whose rows belong together: `keep_together="subject"`.

## A table that is too wide

A table that is wider than the paper goes on on the next page, with its row labels printed again. The letters never
shrink by themselves. To get everything on one page, try a smaller font, `.page(fontsize=8)`, or smaller margins,
`.page(margins=0.5)`.

To choose the columns of each page, write them in lists:

```{.python .pages}
demo = tr.data.demographics()

wide = (
    tr.Report(demo.head(9), row_labels="stat_label", row_groups="variable")
    .title("Table 14.1.1", "Demographics")
    .column_headers(arms)
)
wide.page_breaks(column_groups=[["placebo", "drug_50"], ["drug_100", "Total"]])
```

A column that you forget is an error, so nothing gets lost. By default only the row labels are printed on every page.
`repeat_columns=` lists every column to print on every page, the row labels too:

```{.python .pages}
wide.page_breaks(
    repeat_columns=["stat_label", "Total"],
    column_groups=[["placebo", "drug_50"], ["drug_100"]],
)
```

Notebooks, web pages and Excel show one wide table.

## Place and width

A table that is not as wide as the page stands in the centre. `align="left"` moves it.
`width="100%"` makes it as wide as the page, and `width="89mm"` as wide as one column of a journal:

```{.python .pages}
wide.page(width="100%")
```

## A table without rows

A data frame without rows prints the column headers and the words `No data`. Your own words:

```python
nobody = tr.Report(ae.head(0), row_labels="term", columns=list(arms)).column_headers(
    arms
)
nobody.no_data("No subject had an adverse event.")
```

`valign="middle"` puts them in the middle of the page, and `column_headers=False` leaves out the column headers:

```{.python .pages}
nobody.no_data(
    "No subject had an adverse event.", valign="middle", column_headers=False
)
```

This is for PDF, Word and RTF files. Excel, HTML, Markdown and PNG files have no page to fill, so there the words stand
directly below the column headers or the titles. If only one of several pages has no data, only that page prints the words.
