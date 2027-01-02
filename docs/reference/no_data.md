{{signature}}

## See also

- [A table without rows](../guide/pages.md#a-table-without-rows) in the guide.
- [`Report.replace_text`](replace_text.md) changes the other words of a table.

## Examples

### Your own words

They stand below the column headers:

```python
import pandas as pd
import tabreport as tr

deaths = pd.DataFrame({"term": [], "placebo": [], "drug": []})
report = (
    tr.Report(deaths, row_labels="term")
    .title("Table 14.3.1.9", "Adverse Events Leading to Death")
    .column_headers({"placebo": "Placebo", "drug": "Drug"})
    .add_footnote("Safety population.")
)

report.no_data("No subject had an event.")
```

### In the middle of the page

This is what PDF, Word and RTF files print:

```{.python .pages}
report.no_data("No subject had an event.", valign="middle")
```

Excel, HTML, Markdown and PNG files have no page to fill. There the words stand directly below the column headers.

### Without the column headers

The column headers go, and with them the lines of the table. Titles and footnotes stay where they are:

```{.python .pages}
report.no_data("No subject had an event.", valign="middle", column_headers=False)
```

### For several tables

The step of a list is for all tables that do not say it themselves:

```{.python .same}
other = tr.Report(deaths, row_labels="term").title("Table 14.3.1.10")
tr.Report([report, other]).no_data("No subject had an event.", valign="middle")
```

It can also stand in your own [`tr.Theme()`](own_theme.md).

### When the text is empty

```{.python .error}
report.no_data("")
```
