"""Tables and a figure in one file

Each keeps its own paper and titles, and the page numbers go on through the whole file.
"""

import matplotlib.pyplot as plt

import tabreport as tr

arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
plot, axes = plt.subplots(figsize=(8, 4.5))
axes.bar(list(arms.values()), [75.2, 76.0, 73.8], width=0.6, color="steelblue")
axes.set_ylabel("Mean age (years)")
axes.spines[["top", "right"]].set_visible(False)

demographics = (
    tr.Report(
        tr.data.demographics(),
        row_labels="stat_label",
        row_groups="variable",
        columns=list(arms),
    )
    .title("Table 14.1.14", "Demographics")
    .column_headers(arms, n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72})
    .row_labels(header="Statistic")
    .page(orientation="portrait")
)
ages = tr.Report(plot).title("Figure 14.1.1", "Mean Age by Arm")

report = tr.Report([demographics, ages]).page_header(right="Page {page} of {pages}")

report.save(
    "several-outputs.pdf",
    "several-outputs.docx",
    "several-outputs.rtf",
    "several-outputs.xlsx",
    "several-outputs.md",
)
