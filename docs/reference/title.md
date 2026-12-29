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

### Add a subtitle

A subtitle is the next line of the title. Write it as the second text:

```python
report.title("Demographics", "Safety population, placebo group")
```

To make it look different from the title, format the lines one by one. `rows=1` is the title and `rows=2`
is the subtitle:

```python
(
    report.title("Demographics", "Safety population, placebo group")
    .style(part="title", rows=1, bold=True, font_size=12)
    .style(part="title", rows=2, bold=False, italic=True)
)
```

In the look of a journal article, [`tr.journal`](journal.md) does this for you: the title is bold and the
subtitle is not.

```python
report.title(
    "Table 1. Characteristics of the patients", "Safety population, placebo group"
).pipe(tr.journal)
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
