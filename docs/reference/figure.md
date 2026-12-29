{{signature}}

## See also

- [`Report.save`](save.md) writes the figure to a file.
- [`one_page`](one_page.md) prints a figure and a table on the same page.
- [`save`](save_all.md) writes several figures and tables to one file.
- [Figures](../guide/figures.md) in the guide.

## Examples

### Place a plot on a page

```python
import matplotlib.pyplot as plt
import tabular_report as tr

plot, axes = plt.subplots(figsize=(8, 3.5), layout="constrained")
axes.bar(["Placebo", "Drug 50", "Drug 100"], [75.2, 76.0, 73.8], color="steelblue")
axes.set_ylabel("Mean age (years)")

tr.figure(plot).title("Figure 1", "Mean Age by Treatment Group")
```

### Set the size and the position

With `width` alone, the plot keeps its proportions. `align` and `valign` move it on the page:

```{.python .pages}
tr.figure(plot, width=4, align="left", valign="top").title("Figure 1")
```

With `width` and `height`, the plot is redrawn in the new proportions:

```python
tr.figure(plot, width=5, height=4).title("Figure 1")
```

### Describe the figure for screen readers

```python
report = tr.figure(plot, alt="Bar chart: the mean age is 74 to 76 years in all groups.")
```

### Use an image file

`dpi` sets the resolution of a plot. An image file is placed as it is:

```python
plot.savefig("ages.png", dpi=200)

tr.figure("ages.png", width=5).title("Figure 1").footnote("Source: ages.png.")
```

### Place several plots under one title

Each plot in a list gets its own page:

```python
second, axes = plt.subplots(figsize=(8, 3.5), layout="constrained")
axes.bar(["Placebo", "Drug 50", "Drug 100"], [86, 96, 72], color="seagreen")
axes.set_ylabel("Subjects")

tr.figure([plot, second]).title("Figure 1").save("figures.pdf")
```

A figure of another package, such as `tabular-summary`, keeps its own footnotes on its page. The
lines of `.footnote()` are added on every page, and `.title()` replaces the titles of all.

### When the object is not a plot

```{.python .error}
tr.figure(tr.data.demographics())
```
