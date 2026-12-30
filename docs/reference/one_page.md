{{signature}}

## See also

- [`figure`](figure.md) makes a report from a plot, and [`Report`](report.md) one from a data frame.
- [`save`](save_all.md) writes several reports to one file, each on its own page.
- [Figures](../guide/figures.md#a-figure-and-a-table-on-one-page) in the guide.

## Examples

### Print a table below a figure

```python
import matplotlib.pyplot as plt
import pandas as pd
import tabreport as tr

plot, axes = plt.subplots(figsize=(6, 2.5), layout="constrained")
axes.plot(["Baseline", "Week 8", "Week 16"], [17.6, 16.7, 17.1], marker="o")
axes.set_ylabel("Mean ALT (U/L)")

outliers = pd.DataFrame(
    {
        "subject": ["1023", "1118", "1204"],
        "visit": ["Week 8", "Week 8", "Week 16"],
        "alt": [129, 71, 64],
    }
)

figure = tr.figure(plot).footnote("Symbols: means.")
table = tr.Report(
    outliers, columns={"subject": "Subject", "visit": "Visit", "alt": "ALT (U/L)"}
).footnote("Subjects with a value above 60 U/L.")

report = tr.one_page([figure, table]).title("Figure 1", "ALT over Time")
report
```

On paper, the footnotes of both parts stand at the bottom of the page. `page()` sets the font of
the whole page:

```{.python .pages}
report.page(font="Arial")
```

### Print them beside each other

A list inside the list holds the parts of one row:

```{.python .pages}
tr.one_page([[figure, table]]).title("Figure 1", "ALT over Time").page(font="Arial")
```

Both ways work together. For example, `tr.one_page([[first, second], table])` prints two figures
beside each other and a table below them.

### Give each part a title

The title of a part stands directly above it:

```{.python .pages}
parts = [figure.title("Means"), table.title("Outliers")]
tr.one_page([parts]).title("Figure 1", "ALT over Time").page(font="Arial")
```

### When the parts do not fit

Nothing is cut off. You get an error that says how much room is missing:

```{.python .error}
listing = pd.concat([outliers] * 9)
tr.one_page([figure, tr.Report(listing)]).save("page.pdf")
```

### When a part is not a report

```{.python .error}
tr.one_page([figure, outliers])
```
