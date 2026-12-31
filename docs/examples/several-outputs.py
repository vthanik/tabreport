"""Tables and a figure in one file

Each keeps its own paper and titles, and the page numbers go on through the whole file.
"""

import matplotlib.pyplot as plt

import tabreport as tr


def house_style(report):
    return report.page(page_header={"right": "Page {page} of {npages}"})


arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
plot, axes = plt.subplots(figsize=(8, 4.5))
axes.bar(list(arms.values()), [75.2, 76.0, 73.8], width=0.6, color="steelblue")
axes.set_ylabel("Mean age (years)")
axes.spines[["top", "right"]].set_visible(False)

demographics = (
    tr.Report(tr.data.demographics(), columns={"stat_label": "Statistic", **arms})
    .title("Table 14.1.14", "Demographics")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72})
    .groups("variable")
    .pipe(house_style)
    .page(orientation="portrait")
)
ages = tr.figure(plot).title("Figure 14.1.1", "Mean Age by Arm").pipe(house_style)

report = [demographics, ages]

tr.save(
    report,
    "several-outputs.pdf",
    "several-outputs.docx",
    "several-outputs.rtf",
    "several-outputs.xlsx",
    "several-outputs.md",
)
