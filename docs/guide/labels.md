# Column headers and numbers of subjects

`.column_headers()` names the columns. A header over several columns is a dictionary inside the dictionary.

```python
import tabreport as tr

demo = tr.data.demographics().head(5)

report = tr.Report(
    demo, row_labels="stat_label", columns=["placebo", "drug_50", "drug_100"]
).column_headers(
    {
        "placebo": "Placebo",
        "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"},
    }
)
report
```

A dictionary inside that one makes a third level.

## The number of subjects

`n=` prints the number of subjects below each column header. Write the headers as they are printed:

```python
report.column_headers(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
```

If a header stands over several columns, it gets the number, and the columns below it do not have to:

```python
import pandas as pd

events = pd.DataFrame(
    {
        "term": ["Any adverse event", "General disorders", "Skin disorders"],
        "p_subjects": ["65 (75.6)", "21 (24.4)", "20 (23.3)"],
        "p_events": ["281", "46", "45"],
        "d_subjects": ["84 (87.5)", "51 (53.1)", "39 (40.6)"],
        "d_events": ["427", "124", "111"],
    }
)

tr.Report(events, row_labels="term").column_headers(
    {
        "Placebo": {"p_subjects": "n (%)", "p_events": "Events"},
        "Drug 50": {"d_subjects": "n (%)", "d_events": "Events"},
    },
    n={"Placebo": 86, "Drug 50": 96},
)
```

### Let the package count

With [`tabsummary`](https://github.com/vthanik/tabsummary) you write down once who is counted, and nobody types a number:

```{.python .skip}
import tabsummary as ts

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

tr.Report(data, row_labels="stat", pages="SEX").column_headers(
    {"placebo": "Placebo", "drug_50": "Drug 50"}, n=safety
)
```

The numbers are counted again for each page, here for women and for men.

### All the ways

| You have | You write |
|---|---|
| Subject data of `tabsummary` | `n=safety` |
| The numbers | `n={"Placebo": 86, "Drug 50": 96}` |
| The numbers for each page | `n={("F", "Placebo"): 53, ("M", "Placebo"): 33}`, the value of the page first |
| The same number on every page | `n={("all", "Placebo"): 86}` |
| Your own count in pandas or Polars | `n=adsl.groupby("TRT01A").size()` |
| The treatment is the page, `pages="arm"` | `n={"Placebo": 86, "Drug 50": 96}`. N prints behind the name of the page |
| No number | `n=False` |

### Write N in another way

`n_text=` is the text with the number. Without it, you get "N=86":

```python
counted = report.column_headers(n={"Placebo": 86, "50 mg": 96, "100 mg": 72})
counted.column_headers(n_text="N = {n}")
```

| You want | You write |
|---|---|
| N = 86 | `n_text="N = {n}"` |
| n=86 | `n_text="n={n}"` |
| 86 subjects | `n_text="{n} subjects"` |
| *N* = 86 | `n_text=tr.markdown("*N* = {n}")` |
| Another text for one column only | `columns="Placebo", n_text="all {n}"` |
| Placebo (N=86) on one line | `{"placebo": "Placebo (N={n})"}` |
| No number | `n=False` |
| The same in all your tables | `tr.Theme().column_headers(n_text="N = {n}")`, and `.theme()` with it on each table |

Each of them has an example on the page of
[`.column_headers()`](../reference/column_headers.md#n_text-write-n-in-another-way).

A table of tabsummary can have numbers inside the table too, such as "Women (N=53)". They take the same text, in brackets.
[`.row_groups()`](../reference/row_groups.md#n_text-write-n-beside-a-name-in-another-way) gives them a text of
their own, or removes them.

### When a number is missing

A column header without a number is an error, and so is a number whose header does not exist. Nothing is left out in
silence. If you give a column a new header later, it keeps its number, and a column that `.cells(visible=False)` hides needs
none.

!!! warning "What no program can see"

    If your data frame was calculated with one group of subjects and `n=` counts another one, the number above the
    table is wrong. Take both from the same subject data.

## Two studies side by side

The same header can stand below two different headers. To change the look of one header, name it in `columns=`:

```python
age = pd.DataFrame(
    {
        "stat": ["Mean (SD)", "Median"],
        "a1": ["73.8 (7.94)", "75.5"],
        "p1": ["75.2 (8.59)", "76.0"],
        "a2": ["74.1 (8.02)", "75.0"],
        "p2": ["75.0 (8.40)", "76.5"],
    }
)

(
    tr.Report(age, row_labels="stat")
    .column_headers(
        {
            "Study 1": {"a1": "Active", "p1": "Placebo"},
            "Study 2": {"a2": "Active", "p2": "Placebo"},
        }
    )
    .column_headers(columns="Study 1", color="seagreen")
)
```

For one column below it, write the whole way: `columns="Study 1 > Active"`. `columns="Active"` means both of them. If a
header has several lines, its first line is enough: `"Mild"` finds `"Mild\nn (%)"`. This is the same in every step that has
`columns=`.

## The header above the row labels

`.row_labels(header="Statistic")` sets it. Without it, the place stays empty.

```python
report.row_labels(header="Statistic")
```
