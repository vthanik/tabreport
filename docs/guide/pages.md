# Paper and page breaks

`.page()` is about the paper. If you say nothing, it is US Letter, landscape, with margins of
1 inch and Courier New in 10 points. A second `.page()` changes only what it names.

The pictures on this page show printed pages, without their empty edges.

## Page header and footer

```{.python .pages}
import tabular_report as tr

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
every page. `keep_together=` keeps a class heading with its first terms, and `continuation=`
marks the pages after the first.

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
    cannot print "(continued)" there.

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
