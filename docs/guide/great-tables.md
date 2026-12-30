# Tables from great_tables

`great_tables` is a Python package that makes tables for web pages. Give a finished table
to `tr.Report()`, and save it with `.save("table.pdf", "table.docx")`:

```python
import tabreport as tr
from great_tables import GT, exibble, loc, style

table = (
    GT(exibble[["num", "char", "fctr", "currency", "group"]], groupname_col="group")
    .tab_header("The example table", "Eight rows in two groups")
    .fmt_currency("currency")
    .sub_missing(missing_text="")
    .tab_style(style.fill("lightyellow"), loc.body("currency", rows=[0, 1]))
)

tr.Report(table)
```

A larger one, with sideways text and a coloured title: [a train
timetable](../examples/timetable.md).

!!! tip "Keep each group on one page"

    In a long table, `.page(keep_together=True)` keeps each group on one page. Without it, a page
    can end inside a group. In a PDF, the next page then starts with the heading of the group and
    `(continued)`. `.page(repeat_groups=False)` stops this.

## What is kept, and what is not

- Fonts, sizes, colours, lines, stripes, spacing, groups, summary rows, notes, pictures and
  small charts are kept.
- Change labels, formats and cell styles in `great_tables`. On the report you can still
  use `.title()`, `.footnote("text")`, `.page()`, `.view()`, `.pipe()`, `.save()` and `.to_docx()`.
- Sorting and searching in a web page cannot be printed. An interactive table is saved
  with all its rows.
- Arabic, Hebrew and Hindi are not right in the PDF yet. You get a message. Use the
  Word or RTF file for these.
- Markdown holds only the words, with bold and italic text and links.
