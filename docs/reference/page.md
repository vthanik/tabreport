{{signature}}

## See also

- [`Report.split_by`](split_by.md) starts a new page for each value of a column.
- [`Report.style`](style.md) changes single cells, columns and rows.
- [Page layout](../guide/pages.md) in the guide shows the pages that these settings make.

## Examples

### Set the paper and the font

```{.python .pages}
import tabular_report as tr

demo = tr.data.demographics()
report = tr.Report(demo, columns=["stat_label", "placebo", "drug_50", "drug_100"])

report.page(size="a4", orientation="portrait", margins=0.75, font="Arial", font_size=9)
```

### Add a page header and footer

A list prints several lines. [Placeholders](../guide/placeholders.md) such as `{page}` are filled in
when the file is saved:

```{.python .pages}
report.page(
    page_header={"left": ["Study ABC-123", "Draft"], "right": "Page {page} of {npages}"},
    page_footer={"left": "Confidential"},
)
```

### Draw lines and stripes

```python
report.page(lines="grid")
```

A dictionary changes single lines and keeps the others:

```python
report.page(
    lines={"top": "1.5pt solid navy", "header": "1pt solid navy"}, stripe="#eef3fa"
)
```

### Set the width, height and position of the table

```python
report.page(full_width=True, row_height=20)
```

`place` moves a narrow table, and `spacing` sets the empty lines around each part:

```{.python .pages}
report.title("Demographics").page(place="left", spacing={"title": (0, 2)})
```

Many shells of tables have an empty line below the column labels. It is on every page:

```{.python .pages}
report.title("Demographics").page(spacing={"header": (0, 1)})
```

### Start a new page after a number of rows

`keep_together=True` moves a group to the next page instead of splitting it:

```{.python .pages}
report.groups("variable").page(rows_per_page=12, keep_together=True)
```

`keep_rows` allows a split if enough rows of the group stay on both pages. `repeat_groups` sets the
text behind the repeated heading:

```{.python .pages}
report.groups("variable").page(
    rows_per_page=8,
    keep_together=True,
    keep_rows={"before": 2, "after": 2},
    repeat_groups="(cont.)",
)
```

### Split a wide table

Each panel starts with the first column, or with those in `repeat_columns`:

```{.python .pages}
report.title("Demographics").page(panels=2, continuation="(continued)")
```

A list names the columns of each panel:

```python
report.page(panels=[["placebo"], ["drug_50", "drug_100"]], repeat_columns="stat_label")
```

### Choose the footnote marks

```python
report.footnote("Active treatment.", columns=["drug_50", "drug_100"]).page(
    footnote_marks="symbols"
)
```

### Print the footnotes directly below the table

```{.python .pages}
report.footnote("Active treatment.", columns=["drug_50", "drug_100"]).page(
    footnote_place="table"
)
```

### Use a decimal comma

```python
import pandas as pd

german = pd.DataFrame({"Land": ["Wien", "Graz"], "Wert": ["1,234", "12,5"]})

tr.Report(german).page(decimal_mark=",")
```

### Print a table without rows

```python
tr.Report(demo.head(0), columns=["stat_label", "placebo"]).page(
    empty_text="No subjects met the criteria."
)
```

### When a value is not allowed

```{.python .error}
report.page(size="A4")
```
