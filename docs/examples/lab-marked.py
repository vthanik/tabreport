"""Marked laboratory abnormalities

This table lists the limits that matter for liver safety. Each cell gives the subjects
above the limit and the subjects tested. The numbers come from the public CDISC pilot study.

`.section_labels(own_column=True)` prints each test once, in its own column, and leaves the
repeats blank.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["test", "criterion", "placebo", "drug_50", "drug_100"],
    data=[
        ("Alanine aminotransferase",   "> 3 x ULN",   "2/84", "0/91", "1/72"),
        ("Alanine aminotransferase",   "> 5 x ULN",   "0/84", "0/91", "0/72"),
        ("Aspartate aminotransferase", "> 3 x ULN",   "2/84", "1/91", "1/72"),
        ("Aspartate aminotransferase", "> 5 x ULN",   "0/84", "0/91", "0/72"),
        ("Alkaline phosphatase",       "> 1.5 x ULN", "3/84", "1/91", "1/72"),
        ("Alkaline phosphatase",       "> 2 x ULN",   "3/84", "0/91", "1/72"),
        ("Bilirubin",                  "> 1.5 x ULN", "1/84", "1/90", "3/72"),
        ("Bilirubin",                  "> 2 x ULN",   "1/84", "0/90", "1/72"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="criterion", sections="test")
    .title("Table 14.3.4.4", "Marked Laboratory Abnormalities", "Safety Population")
    .section_labels(own_column=True)
    .column_labels(
        {
            "test": "Lab Test",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
        },
        row_labels="Limit",
    )
    .add_footnote(
        "Each cell shows subjects above the limit / subjects with a result after baseline.",
        "ULN = upper limit of normal.",
    )
    .cells(columns=["placebo", "drug_50", "drug_100"], align="center", width=0.9)
)

report.save(
    "lab-marked.pdf",
    "lab-marked.docx",
    "lab-marked.rtf",
    "lab-marked.xlsx",
    "lab-marked.md",
)
