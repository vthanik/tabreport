"""Prior and concomitant medication

A medication table groups the drugs by class. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["drug", "level", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Any prior medication",            0, "38 (44.2)", "35 (36.5)", "18 (25.0)", "91 (35.8)"),
        ("Alimentary tract and metabolism", 0, "10 (11.6)", "10 (10.4)", "8 (11.1)",  "28 (11.0)"),
        ("Calcium",                         1, "7 (8.1)",   "6 (6.3)",   "3 (4.2)",   "16 (6.3)"),
        ("Nizatidine",                      1, "1 (1.2)",   "0",         "4 (5.6)",   "5 (2.0)"),
        ("Metformin hydrochloride",         1, "1 (1.2)",   "1 (1.0)",   "0",         "2 (0.8)"),
        ("Simeticone",                      1, "0",         "2 (2.1)",   "0",         "2 (0.8)"),
        ("Blood and blood forming organs",  0, "0",         "1 (1.0)",   "0",         "1 (0.4)"),
        ("Ferrous sulfate",                 1, "0",         "1 (1.0)",   "0",         "1 (0.4)"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "drug": "Drug class\n  Drug",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.1.7", "Prior Medication by Drug Class", "Safety Population")
    .footnote("The most frequent drugs of two classes are shown.")
    .style(columns="drug", indent_by="level")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
)

report.save(
    "medications.pdf",
    "medications.docx",
    "medications.rtf",
    "medications.xlsx",
    "medications.md",
)
