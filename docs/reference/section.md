{{signature}}

## See also

- [`Report.split_by`](split_by.md) makes the sections from a column, each with its own line.
- [`tr.save`](save_all.md) saves several tables in one file.
- [`Report.title`](title.md) sets the lines above it.

## Examples

### One table for each sex, in one file

Each table has its own columns and numbers, and the line says which one it is:

```python
import tabreport as tr

bp = tr.data.blood_pressure_by_sex()
names = {"F": "Female", "M": "Male"}
reports = [
    tr.Report(bp[bp["sex"] == sex], columns=["stat_label", "placebo", "drug_50", "drug_100"])
    .title("Table 14.3.7", "Blood Pressure by Sex")
    .section(f"Sex: {name}")
    .groups("param", "visit")
    for sex, name in names.items()
]
tr.save(reports, "blood-pressure.pdf")

reports[0]
```

### Change its look, and the space around it

The numbers are the blank lines above and below it:

```python
reports[0].style(part="section", bold=False, italic=True).page(spacing={"section": (0, 1)})
```

### When the sections come from a column

`.split_by()` prints the line itself, so its text belongs into `label=`:

```{.python .error}
tr.Report(bp).split_by("sex").section("Sex: Female")
```
