# `tr.figure()`

{{signature}}

## Examples

```python
import matplotlib.pyplot as plt
import tabular_report as tr

plot, axes = plt.subplots(figsize=(8, 3.5))
axes.bar(["Placebo", "Drug 50", "Drug 100"], [75.2, 76.0, 73.8], color="steelblue")
axes.set_ylabel("Mean age")

tr.figure(plot).title("Figure 1", "Mean Age by Arm")
```

There is more in the guide: [Figures](../guide/figures.md).
