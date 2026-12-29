# `.save()`

This saves one table. To put several tables into one file, use [`tr.save()`](save_all.md).

{{signature}}

## See also

- [`tr.save()`](save_all.md) puts several tables into one file.
- [`.frame`](frame.md) gives the printed values.
- [Files](../guide/files.md) in the guide.

## Examples

```python
from pathlib import Path

import tabular_report as tr

report = tr.Report(tr.data.demographics()).title("Demographics")
report.save("demo.docx", Path("demo.pdf"))
```

The printed values as a CSV file beside it, `demo.csv`, to [check the
table](../guide/files.md#the-printed-values-to-check-the-table):

```python
report.save("demo.rtf", data=True)
```

A web app can send the file without writing it to the disk:

```python
import io

buffer = io.BytesIO()
report.save(buffer, format="pdf")
print(buffer.getvalue()[:8])
```
