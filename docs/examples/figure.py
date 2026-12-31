"""Mean blood pressure

A plot with titles, a note and a page header. The numbers are the means of the vital signs table.
"""

import matplotlib.pyplot as plt

import tabreport as tr

visits = ["Baseline", "Week 8", "Week 16", "End of Treatment"]
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
data = tr.data.vital_signs()
data = data[(data["paramcd"] == "DIABP") & (data["stat_label"] == "Mean (SD)")]
means = data.set_index("visit").loc[visits, list(arms)]
means = means.apply(lambda column: column.str.split(" ").str[0].astype(float))

plot, axes = plt.subplots(figsize=(9, 5))
for arm, marker in {"placebo": "o", "drug_50": "s", "drug_100": "^"}.items():
    axes.plot(visits, means[arm], marker=marker, label=arms[arm])
axes.set_xlabel("Visit")
axes.set_ylabel("Mean diastolic blood pressure (mmHg)")
axes.spines[["top", "right"]].set_visible(False)
axes.legend(frameon=False)

report = (
    tr.figure(plot)
    .title(
        "Figure 14.3.5.1", "Mean Diastolic Blood Pressure by Visit", "Safety Population"
    )
    .footnote("The means are those of the vital signs table.")
    .page(page_header={"right": "Page {page} of {npages}"})
)

report.save("figure.pdf", "figure.docx", "figure.rtf", "figure.xlsx", "figure.md")
