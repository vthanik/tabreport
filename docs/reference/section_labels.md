{{signature}}

## See also

- [`Report`](report.md) names the sections with `sections=`.
- [`Report.blank_lines`](blank_lines.md) sets the empty lines between them.
- [Groups of rows](../guide/groups.md) in the guide.

## Examples

### `own_column=`: print the names in columns

```python
import tabreport as tr

vitals = tr.data.vital_signs().query("visit in ['Baseline', 'Week 8']").head(8)
report = tr.Report(
    vitals, row_labels="stat_label", sections=["param", "visit"]
).column_labels({"placebo": "Placebo", "drug_50": "Drug 50"})

report.section_labels(own_column=True)
```

### One in a row, one in a column

Name the sections with a column of their own. The others stand in rows:

```python
report.section_labels(own_column=["visit"])
```

### Change the look

`sections=` names a column of the sections, or one name by its text. Without it the look is for all names:

```python
report.section_labels(sections="param", color="navy").section_labels(
    sections="Week 8", italic=True
)
```

The names are bold by default, so `bold=False` makes them plain:

```python
report.section_labels(bold=False, underline=True, fontsize=9)
```

```python
report.section_labels(sections="param", align="center", background="#e8eef6")
```

### `n_text=`: write N beside a name in another way

A table of [`tabsummary`](https://github.com/vthanik/tabsummary) prints the number of subjects beside the name of a
section, or beside the name of a subgroup. The number has the same text as in the column labels. So one step changes
both:

```{.python .skip}
import pandas as pd
import tabsummary as ts

people = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6],
        "arm": ["Drug", "Drug", "Drug", "Placebo", "Placebo", "Placebo"],
        "sex": ["Women", "Women", "Men", "Women", "Men", "Men"],
        "rash": ["Yes", "No", "Yes", "No", "Yes", "No"],
    }
)
study = ts.subject_data(people, id="id", by="arm", labels={"sex": "Sex", "rash": "Rash"})
table = study.table(sections="sex").add_count("rash")

print(table.column_labels(n_text="N = {n}"))
```

```text
────────────────────────────
          Drug      Placebo
Sex       N = 3      N = 3
  Rash    n (%)      n (%)
────────────────────────────
Men       N = 1      N = 2
  No    0          1 ( 50.0)
  Yes   1 (100)    1 ( 50.0)

Women     N = 2      N = 1
  No    1 ( 50.0)  1 (100)
  Yes   1 ( 50.0)  0
────────────────────────────
```

`n_text=` here is only for the numbers inside the table. `{n}` is the place of the number:

| To print | Write |
|---|---|
| Women 53 | `n_text="{n}"` |
| Women N = 53 | `n_text="N = {n}"` |
| Women *N* = 53 | `n_text=tr.markdown("*N* = {n}")` |
| No number | `n=False` |

```{.python .skip}
print(table.section_labels(n_text="{n}"))
```

```text
────────────────────────────
          Drug      Placebo
Sex       (N=3)      (N=3)
  Rash    n (%)      n (%)
────────────────────────────
Men         1          2
  No    0          1 ( 50.0)
  Yes   1 (100)    1 ( 50.0)

Women       2          1
  No    1 ( 50.0)  1 (100)
  Yes   1 ( 50.0)  0
────────────────────────────
```

The text is for all sections, so it cannot stand in one step with `sections=`. For the same text in all your tables,
write the step in a [theme](own_theme.md).

### `n=`: print no number beside a name

`n=False` leaves out the numbers inside the table:

```{.python .skip}
print(table.section_labels(n=False))
```

```text
────────────────────────────
          Drug      Placebo
Sex       (N=3)      (N=3)
  Rash    n (%)      n (%)
────────────────────────────
Men
  No    0          1 ( 50.0)
  Yes   1 (100)    1 ( 50.0)

Women
  No    1 ( 50.0)  1 (100)
  Yes   1 ( 50.0)  0
────────────────────────────
```

`.column_labels(n=False)` leaves out only the numbers in the column labels. The number beside "Women" stays, because it is
the 100% of the rows below it. A reader needs it to understand "1 (50.0)".

### Print no names

The rows stay in their groups, with the empty lines between them:

```python
report.section_labels(visible=False)
```

### When there is no such section

```{.python .error}
report.section_labels(sections="Week 9", italic=True)._repr_html_()
```
