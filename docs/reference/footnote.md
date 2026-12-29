# `.footnote()`

{{signature}}

## See also

- [`.title()`](title.md) for the lines above the table.
- [Titles and notes](../guide/notes.md) in the guide.

## Examples

Text alone is a line below the table. With a place, the note gets a mark:

```python
import tabular_report as tr

demo = tr.data.demographics()
columns = {"stat_label": "Statistic", "placebo": "Placebo", "Total": "Total"}

(
    tr.Report(demo, columns=columns)
    .footnote("Source: the public CDISC pilot study.")
    .footnote("All arms together.", columns="Total")
    .footnote("SD = standard deviation.", rows={"stat_label": "Mean (SD)"})
)
```

`own_page=True` prints long notes on a page after the table. The
[guide](../guide/notes.md#long-notes-on-a-page-of-their-own) shows such a page.
