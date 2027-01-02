"""Protocol deviations

A deviations table counts the subjects with each kind of deviation. One subject can be
counted in more than one row, so a note says so. The numbers are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["type", "row", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Any deviation", "Subjects with at least one",  "19 (22.1)", "27 (28.1)", "18 (25.0)", "64 (25.2)"),
        ("Eligibility",   "Inclusion criterion not met", "3 (3.5)",   "5 (5.2)",   "2 (2.8)",   "10 (3.9)"),
        ("Eligibility",   "Exclusion criterion met",     "2 (2.3)",   "3 (3.1)",   "2 (2.8)",   "7 (2.8)"),
        ("Study conduct", "Visit outside the window",    "9 (10.5)",  "12 (12.5)", "8 (11.1)",  "29 (11.4)"),
        ("Study conduct", "Prohibited medication",       "4 (4.7)",   "6 (6.3)",   "5 (6.9)",   "15 (5.9)"),
        ("Study conduct", "Wrong dose taken",            "1 (1.2)",   "3 (3.1)",   "2 (2.8)",   "6 (2.4)"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="row", sections="type")
    .title("Table 14.1.3", "Major Protocol Deviations", "Safety Population")
    .column_labels(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72, "Total": 254},
        row_labels="Category\n  Deviation",
    )
    .add_footnote("A subject can be counted in more than one row.")
)

report.save(
    "deviations.pdf",
    "deviations.docx",
    "deviations.rtf",
    "deviations.xlsx",
    "deviations.md",
)
