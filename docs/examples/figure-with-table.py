"""Figure with a table below it

The plot and its numbers stand on one page, with one title and one set of notes. The numbers come
from the vital signs table.
"""

import matplotlib.pyplot as plt

import tabreport as tr

visits = ["Baseline", "Week 8", "Week 16", "End of Treatment"]
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
data = tr.data.vital_signs()
data = data[(data["paramcd"] == "DIABP") & data["stat_label"].isin(["n", "Mean (SD)"])]
means = (
    data[data["stat_label"] == "Mean (SD)"].set_index("visit").loc[visits, list(arms)]
)
means = means.apply(lambda column: column.str.split(" ").str[0].astype(float))

plot, axes = plt.subplots(figsize=(7, 3.8), layout="constrained")
for arm, marker in {"placebo": "o", "drug_50": "s", "drug_100": "^"}.items():
    axes.plot(visits, means[arm], marker=marker, label=arms[arm])
axes.set_ylabel("Mean diastolic blood pressure (mmHg)")
axes.spines[["top", "right"]].set_visible(False)
axes.legend(frameon=False)

figure = tr.Report(plot).add_footnote("Symbols: means at each visit.")
table = (
    tr.Report(data, row_labels="stat_label", row_groups="visit", columns=list(arms))
    .column_headers(arms, n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72})
    .row_labels(header="Visit\n  Statistic")
    .add_footnote({"n": "number of subjects with a value", "SD": "standard deviation"})
)

report = (
    tr.one_page([figure, table])
    .title(
        "Figure 14.3.5.2", "Mean Diastolic Blood Pressure by Visit", "Safety Population"
    )
    .page(orientation="portrait")
    .page_header(right="Page {page} of {pages}")
)

report.save(
    "figure-with-table.pdf",
    "figure-with-table.docx",
    "figure-with-table.rtf",
    "figure-with-table.xlsx",
    "figure-with-table.md",
)
