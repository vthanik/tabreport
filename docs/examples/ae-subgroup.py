"""Adverse events by age group

Two rows of headings: the arm above, the age groups below. `n=` prints the number of
subjects below each age group. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["category", "placebo_lt65", "placebo_ge65", "drug_50_lt65", "drug_50_ge65", "drug_100_lt65", "drug_100_ge65"],
    data=[
        ("Any adverse event",     "10 (71.4)", "55 (76.4)", "8 (100.0)", "76 (86.4)", "10 (90.9)", "58 (95.1)"),
        ("Related to study drug", "9 (64.3)",  "34 (47.2)", "8 (100.0)", "69 (78.4)", "10 (90.9)", "54 (88.5)"),
        ("Severe",                "0",         "5 (6.9)",   "1 (12.5)",  "15 (17.0)", "1 (9.1)",   "7 (11.5)"),
        ("Serious",               "0",         "0",         "0",         "2 (2.3)",   "0",         "1 (1.6)"),
        ("Leading to death",      "0",         "2 (2.8)",   "0",         "1 (1.1)",   "0",         "0"),
    ],
)  # fmt: skip

subjects = {
    ("Placebo", "< 65 years"): 14,
    ("Placebo", "≥ 65 years"): 72,
    ("Drug 50", "< 65 years"): 8,
    ("Drug 50", "≥ 65 years"): 88,
    ("Drug 100", "< 65 years"): 11,
    ("Drug 100", "≥ 65 years"): 61,
}

report = (
    tr.Report(data, row_labels="category")
    .title("Table 14.3.1.6", "Adverse Events by Age Group", "Safety Population")
    .row_labels("Category")
    .column_headings(
        {
            "Placebo": {"placebo_lt65": "< 65 years", "placebo_ge65": "≥ 65 years"},
            "Drug 50": {"drug_50_lt65": "< 65 years", "drug_50_ge65": "≥ 65 years"},
            "Drug 100": {"drug_100_lt65": "< 65 years", "drug_100_ge65": "≥ 65 years"},
        },
        n=subjects,
    )
)

report.save(
    "ae-subgroup.pdf",
    "ae-subgroup.docx",
    "ae-subgroup.rtf",
    "ae-subgroup.xlsx",
    "ae-subgroup.md",
)
