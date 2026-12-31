{{signature}}

## See also

- [`save`](save_all.md) writes several reports to one file.
- [`Report.frame`](frame.md) returns the printed values as a data frame.
- [Files](../guide/files.md) in the guide.

## Examples

### Save one table in several formats

```python
from pathlib import Path

import tabreport as tr

report = tr.Report(
    tr.data.demographics(),
    columns={"variable": "", "stat_label": "", "placebo": "Placebo", "Total": "All"},
).title("Demographics")
report.save("demo.docx", "demo.rtf", Path("demo.pdf"))
```

### Save a table as a picture

This needs the package `pypdfium2`. The [guide](../guide/files.md#a-table-as-a-picture) says what the
picture shows:

```{.python .same}
report.save("demo.png")
```

### Save a table in Excel

This needs the package `xlsxwriter`. The [guide](../guide/files.md#a-table-in-excel) says what is a number there and
what is text:

```{.python .same}
report.save("demo.xlsx")
```

### Save the printed values for checking

This also writes `demo.csv`:

```{.python .same}
report.save("demo.rtf", data=True)
```

A file name sets another place or format:

```{.python .same}
report.save("demo.rtf", data="demo-values.json")
```

### Write to memory

A web application can send the file without writing it to disk. A file object has no extension, so
`format` is required:

```python
import io

buffer = io.BytesIO()
report.save(buffer, format="pdf")
print(buffer.getvalue()[:8])
```

### When the extension is unknown

```{.python .error}
report.save("demo.txt")
```
