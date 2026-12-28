# `.page()`

{{signature}}

## Examples

Paper, font and page header:

```python
import tabular_report as tr

demo = tr.data.demographics()
report = tr.Report(demo, columns=["stat_label", "placebo", "drug_50", "drug_100"])

report.page(
    size="a4",
    orientation="portrait",
    font="Arial",
    font_size=9,
    page_header={"left": "Draft", "right": "Page {page} of {npages}"},
)
```

`{page}` and the other [words in curly brackets](../guide/placeholders.md) are explained in
the guide.

Lines and stripes:

```python
report.page(
    lines={"top": "1.5pt solid navy", "header": "1pt solid navy"}, stripe="#eef3fa"
)
```

A table as wide as the page:

```python
report.page(full_width=True, lines="grid")
```

A wide table in two parts, each with the first column:

```python
report.title("Demographics").page(panels=2, continuation="(continued)")
```
