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

tr.Report(sales)
```

## 2. Choose the columns and name them

Write the name in the data first, then the label to print. A column that you do not name
is left out, and the order you write is the order on the page.

```python
labels = {"product": "Product", "units": "Units", "revenue": "Revenue"}

tr.Report(sales, columns=labels)
```

## 3. Add a title and a note

Put the steps in round brackets, one on each line.

```python
report = (
    tr.Report(sales, columns=labels)
    .title("Sales by product", "All shops, 2026")
    .footnote("Online sales only.")
)
report
```

!!! note "Keep the result"

    Every step gives back a new report. `report.title("...")` alone changes nothing, so
    write `report = report.title("...")`.

## 4. Change how cells look

Say **which cells** first, then **how** they look.

```python
report = (
    report.style(columns="revenue", format=",.2f")
    .style(rows={"product": "Total"}, bold=True, border_top="0.5pt solid black")
    .style(cells=lambda df: df[["units"]] < 100, color="firebrick")
)
report
```

## 5. Set up the page and save

```python
report = report.page(
    size="a4",
    orientation="portrait",
    font="Arial",
    page_header={"left": "Shop report", "right": "Page {page} of {npages}"},
)

report.save("sales.pdf", "sales.docx", "sales.rtf", "sales.xlsx")
```

The end of the file name decides the kind of file. `{page}` and `{npages}` are filled in
on each page of the files. The view on this site has no pages, so you do not see them here.

## Where to go next

- [Columns and numbers](columns.md) is about labels, widths, number formats and missing
  values.
- [Examples](../examples/index.md) has finished clinical tables. Start from the one that is
  closest to yours.
- [Use with an AI assistant](../skill.md) has prompts to copy, if Claude Code, Codex or another assistant
  writes your programs.
