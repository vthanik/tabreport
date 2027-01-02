# Get started

This page makes one table and improves it step by step. You can copy each block. What a
block makes stands directly below it.

## Four words you will meet

Data frame
:   A table in Python, from pandas or Polars. It has named columns.

Report
:   The table while you are building it. `tr.Report(sales)` makes one from the data frame
    `sales`.

Step
:   One thing you add to the report, such as `.title("...")`. Steps are written one below
    the other.

Page header
:   The line at the top edge of the paper. It is not the same as the column headers of the
    table.

## Install the package

Type this in a terminal. [Installation](install.md) explains each step, also for Windows, uv and Jupyter:

```bash
pip install git+https://github.com/vthanik/tabreport pandas
```

## 1. Start from a data frame

Name the column whose texts say what each row is. This column always comes first:

```python
import pandas as pd
import tabreport as tr

sales = pd.DataFrame(
    {
        "product": ["Keyboard", "Mouse", "Monitor", "Total"],
        "units": [120, 310, 45, 475],
        "revenue": [5988.00, 6045.00, 10305.00, 22338.00],
    }
)

tr.Report(sales, row_labels="product")
```

## 2. Name the columns

Write the name in the data first, then the text to print. Every other column keeps its name.

```python
report = (
    tr.Report(sales, row_labels="product")
    .column_headers({"units": "Units", "revenue": "Revenue"})
    .row_labels(header="Product")
)
report
```

Put the steps in round brackets, one on each line.

## 3. Add a title and a footnote

```python
report = report.title("Sales by product", "All shops, 2026").add_footnote(
    "Online sales only."
)
report
```

!!! note "Keep the result"

    Every step gives back a new report. `report.title("...")` alone changes nothing, so
    write `report = report.title("...")`.

## 4. Change numbers and cells

Say **which cells** first, then **how** they look.

```python
report = (
    report.precision(",.2f", columns="Revenue")
    .cells(rows="Total", bold=True)
    .borders("above", rows="Total")
    .cells(columns="Units", when="<100", color="firebrick")
)
report
```

A step takes the name of a column in the data, `"revenue"`, or its header, `"Revenue"`.

## 5. Set up the page and save

```python
report = report.page(size="a4", orientation="portrait").page_header(
    left="Shop report", right="Page {page} of {pages}"
)

report.save("sales.pdf", "sales.docx", "sales.rtf", "sales.xlsx")
```

The end of the file name decides the kind of file. `{page}` and `{pages}` are filled in
on each page of the files.

## Where to go next

- [Columns and numbers](columns.md) is about column headers, widths, decimals and missing values.
- [Examples](../examples/index.md) has finished clinical tables. Start from the one that is
  closest to yours.
- [Use with an AI assistant](../skill.md) has prompts to copy, if Claude Code, Codex or another assistant
  writes your programs.
