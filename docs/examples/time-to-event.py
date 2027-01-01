"""Time to event

A time-to-event table mixes counts, medians with intervals, and a hazard ratio that
compares two arms. The numbers are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["block", "row", "placebo", "drug_100"],
    data=[
        ("Subjects",                "With event",      "52 (60.5)",      "31 (43.1)"),
        ("Subjects",                "Censored",        "34 (39.5)",      "41 (56.9)"),
        ("Time to event (months)",  "Median (95% CI)", "7.4 (6.1, 9.0)", "11.8 (9.5, NE)"),
        ("Time to event (months)",  "Q1, Q3",          "3.9, 12.6",      "6.2, NE"),
        ("Comparison with placebo", "Hazard ratio",    "",               "0.58 (0.37, 0.91)"),
        ("Comparison with placebo", "p-value",         "",               "0.017"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="row", sections="block")
    .title("Table 14.2.2", "Time to First Event", "Full Analysis Set")
    .column_labels(
        {"placebo": "Placebo", "drug_100": "Drug 100"},
        n={"Placebo": 86, "Drug 100": 72},
        row_labels="Parameter\n  Statistic",
    )
    .cells(columns=["placebo", "drug_100"], align="center")
    .add_footnote(
        "Medians are Kaplan-Meier estimates. NE = not estimable.",
        "The hazard ratio is shown with its 95% confidence interval.",
    )
)

report.save(
    "time-to-event.pdf",
    "time-to-event.docx",
    "time-to-event.rtf",
    "time-to-event.xlsx",
    "time-to-event.md",
)
