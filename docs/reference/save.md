{{signature}}

## See also

- [`Report`](report.md) with a list puts several tables and figures in one file.
- [`Report.frame`](frame.md) returns the printed values as a data frame.
- [Files](../guide/files.md) in the guide.

## Examples

### Save one table in several formats

```python
from pathlib import Path

import tabreport as tr

report = (
    tr.Report(
        tr.data.demographics(),
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "Total"],
    )
    .title("Demographics")
    .column_headers({"placebo": "Placebo", "Total": "All"})
)
report.save("demo.docx", "demo.rtf", Path("demo.pdf"), "demo.xlsx")
```

### Save one file for each value

This writes `bp_F.docx` and `bp_M.docx`:

```{.python .same}
pressure = tr.data.blood_pressure_by_sex()

tr.Report(
    pressure, row_labels="stat_label", row_groups=["param", "visit"], pages="sex"
).save("bp_{sex}.docx")
```

### Save one file for each table

A dictionary gives the tables their names. This writes `t_1.docx`, `t_2.docx` and `all.docx`:

```{.python .same}
first = report.title("Table 1", "Demographics")
second = tr.Report(pressure, row_labels="stat_label", pages="sex").title("Table 2")

tr.Report({"t_1": first, "t_2": second}).save("{name}.docx", "all.docx")
```

If a table fails, no file is written. The message
[lists all tables that failed](../guide/files.md#many-tables).

### Save a table as a picture

This needs the package `pypdfium2`. The [guide](../guide/files.md#a-table-as-a-picture) says what the
picture shows:

```{.python .same}
report.save("demo.png", dpi=200)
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

A web application can send the file without writing it to disk. A file object has no name, so
`format=` is needed:

```python
import io

buffer = io.BytesIO()
report.save(buffer, format="pdf")
print(buffer.getvalue()[:8])
```

### When the ending is unknown

```{.python .error}
report.save("demo.txt")
```
