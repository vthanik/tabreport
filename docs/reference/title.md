{{signature}}

## See also

- [`Report.footnote`](footnote.md) adds text below the table.
- [`markdown`](markdown.md) formats text as bold, italic or superscript.

## Examples

### Set several title lines

```python
import tabular_report as tr

demo = tr.data.demographics()
report = tr.Report(demo, columns=["stat_label", "placebo"])

report.title("Table 14.1.1", "Demographics", "Safety Population")
```

### Format a title

[`.style()`](style.md) changes the font of a title line, and [`tr.markdown()`](markdown.md) formats single
words:

```python
report.title("Table 14.1.1", tr.markdown("Demographics (*safety population*)")).style(
    part="title", rows=1, bold=True
)
```

### Print a curly bracket

Curly brackets mark [placeholders](../guide/placeholders.md), so write them twice:

```python
report.title("Set {{A, B}}")
```
