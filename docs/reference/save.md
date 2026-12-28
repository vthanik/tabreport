# `.save()`

This saves one table. To put several tables into one file, use [`tr.save()`](save_all.md).

{{signature}}

## Examples

```python
from pathlib import Path

import tabular_report as tr

report = tr.Report(tr.data.demographics()).title("Demographics")
report.save("demo.docx", Path("demo.pdf"))
```

A web app can send the file without writing it to the disk:

```python
import io

buffer = io.BytesIO()
report.save(buffer, format="pdf")
print(buffer.getvalue()[:8])
```
