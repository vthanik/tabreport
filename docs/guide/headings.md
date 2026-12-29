# Headings over columns

A heading over several columns is called a spanner here.

```python
import tabular_report as tr

demo = tr.data.demographics().head(5)
columns = {
    "stat_label": "Statistic",
    "placebo": "Placebo",
    "drug_50": "50 mg",
    "drug_100": "100 mg",
}

tr.Report(demo, columns=columns).spanners({"Active drug": ["drug_50", "drug_100"]})
```

## Two levels

Put a dictionary inside the list:

```python
(
    tr.Report(demo, columns=columns).spanners(
        {"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]}
    )
)
```

## Two studies side by side

The same label can stand under two headings.

```python
import pandas as pd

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
    tr.Report(
        age,
        columns={
            "stat": "",
            "a1": "Active",
            "p1": "Placebo",
            "a2": "Active",
            "p2": "Placebo",
        },
    )
    .spanners({"Study 1": ["a1", "p1"], "Study 2": ["a2", "p2"]})
    .show_n({"a1": 72, "p1": 86, "a2": 70, "p2": 84})
    .style(spanner="Study 1", color="seagreen")
)
```

`spanner=` in [`.style()`](../reference/style.md) and
[`.footnote()`](../reference/footnote.md) names a heading by its text.
