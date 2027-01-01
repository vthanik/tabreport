{{signature}}

It is for a table that knows which of its texts are names of statistics, such as one of
[`tabsummary`](https://github.com/vthanik/tabsummary). In a data frame these names are your own text: change them with
[`.texts()`](texts.md).

## See also

- [`Report.texts`](texts.md) prints another text in place of any other one.
- [`Report.column_labels`](column_labels.md) changes the labels of the columns, also those of a comparison.
- [`Report.section_labels`](section_labels.md) says where the names of the sections stand.

## Examples

All examples continue with this table:

```{.python .skip}
import pandas as pd
import tabreport as tr
import tabsummary as ts

people = pd.DataFrame(
    {
        "arm": ["Drug", "Drug", "Drug", "Placebo", "Placebo", "Placebo"],
        "sex": ["Women", "Women", "Men", "Women", "Men", "Men"],
        "age": [54, 61, 47, 66, 58, 71],
    }
)
study = ts.subject_data(people, id=ts.ROW, by="arm", labels={"sex": "Sex", "age": "Age"})
table = study.table().add_summary("age", stats=["mean (sd)", "median"]).add_count("sex")
report = tr.Report(table)
print(report)
```

```text
─────────────────────────────────────
                Drug        Placebo
                (N=3)        (N=3)
─────────────────────────────────────
Age
  Mean (SD)  54.0 (7.00)  65.0 (6.56)
  Median     54.0         66.0

Sex, n (%)
  Men         1 (33.3)     2 (66.7)
  Women       2 (66.7)     1 (33.3)
─────────────────────────────────────
```

### `names`: another text

Write the statistic as it prints, then your text. It stands wherever this name stood:

```{.python .skip}
print(report.stat_labels({"n (%)": "No. (%)", "Mean (SD)": "Mean ± SD"}))
```

```text
─────────────────────────────────────
                Drug        Placebo
                (N=3)        (N=3)
─────────────────────────────────────
Age
  Mean ± SD  54.0 (7.00)  65.0 (6.56)
  Median     54.0         66.0

Sex, No. (%)
  Men         1 (33.3)     2 (66.7)
  Women       2 (66.7)     1 (33.3)
─────────────────────────────────────
```

### `visible=False`: leave the names out

The name goes if another one stands beside it, here "Sex". "Mean (SD)" and "Median" stay, because they are all that these
rows are called:

```{.python .skip}
print(report.stat_labels(visible=False))
```

```text
─────────────────────────────────────
                Drug        Placebo
                (N=3)        (N=3)
─────────────────────────────────────
Age
  Mean (SD)  54.0 (7.00)  65.0 (6.56)
  Median     54.0         66.0

Sex
  Men         1 (33.3)     2 (66.7)
  Women       2 (66.7)     1 (33.3)
─────────────────────────────────────
```

If rows with different statistics would lose their names, only the most frequent one goes. The others stay, and a footnote
of the table names the statistic that is gone: "n (%) where no other statistic is named."

### `own_column=True`: a column for the names

```{.python .skip}
print(report.stat_labels(own_column=True))
```

```text
────────────────────────────────────────────
                       Drug        Placebo
                       (N=3)        (N=3)
────────────────────────────────────────────
Age      Mean (SD)  54.0 (7.00)  65.0 (6.56)
         Median     54.0         66.0

Sex      n (%)
  Men                1 (33.3)     2 (66.7)
  Women              2 (66.7)     1 (33.3)
────────────────────────────────────────────
```

The column is called `"statistic"`. Give it a label with `.column_labels({"statistic": "Statistic"})`.

### The same names in all tables

Put the step into your theme. A table without this statistic stays as it is:

```python
import tabreport as tr

ours = tr.Theme().stat_labels({"n (%)": "No. (%)"})
```

## Errors

A data frame does not say which of its texts are names of statistics:

```{.python .error}
frame = tr.data.demographics()
print(tr.Report(frame, row_labels="stat_label").stat_labels(visible=False))
```
