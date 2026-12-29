# One look for all tables

Write the look of your team once, as a function that gets a report and gives it back. Then
put it into every chain with `.pipe()`.

```python
import tabular_report as tr


def house_style(report):
    return report.page(
        font="Arial",
        font_size=9,
        lines={"top": "1.5pt solid seagreen", "bottom": "1.5pt solid seagreen"},
        page_header={"right": "Page {page} of {npages}"},
    ).style(part="header", background="honeydew")


demo = tr.data.demographics()
columns = {"stat_label": "Statistic", "placebo": "Placebo", "drug_50": "Drug 50"}

(
    tr.Report(demo, columns=columns)
    .pipe(house_style)
    .title("Demographics")
    .groups("variable")
)
```

!!! tip "Put it first"

    A later step can then still change something for one table.

## The look of a journal article

`tr.journal` is such a function, and it comes with the package: portrait paper, Times New
Roman, horizontal lines only, no colours.

```python
(
    tr.Report(demo, columns=columns)
    .pipe(tr.journal)
    .title("Table 1. Baseline characteristics")
    .show_n({"placebo": 86, "drug_50": 96})
    .groups("variable")
    .footnote("SD, standard deviation.")
)
```

!!! note "Read the rules of your journal"

    Journals differ in small things, so read the rules of yours.

## Settings for your function

`.pipe()` hands more values to your function:

```python
def draft(report, version):
    return report.page(page_footer={"left": f"Draft {version}"})


tr.Report(demo.head(3), columns=columns).pipe(draft, version=3)
```
