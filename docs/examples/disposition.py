"""Subject disposition

A disposition table counts who finished the study and why the others stopped.
The numbers are made up for this example.

`indent_by="level"` reads from the column `level` how far to indent each row. The column
itself is not printed.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["row", "level", "placebo", "drug_50", "drug_100"],
    data=[
        ("Randomised",            0, "86",        "96",        "72"),
        ("Completed the study",   0, "58 (67.4)", "25 (26.0)", "27 (37.5)"),
        ("Discontinued",          0, "28 (32.6)", "71 (74.0)", "45 (62.5)"),
        ("Adverse event",         1, "8 (9.3)",   "44 (45.8)", "36 (50.0)"),
        ("Withdrawal by subject", 1, "9 (10.5)",  "10 (10.4)", "8 (11.1)"),
        ("Lost to follow-up",     1, "1 (1.2)",   "1 (1.0)",   "0"),
        ("Other",                 1, "10 (11.6)", "16 (16.7)", "1 (1.4)"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "row": "Status\n  Reason",
            "placebo": "Placebo\nn (%)",
            "drug_50": "Drug 50\nn (%)",
            "drug_100": "Drug 100\nn (%)",
        },
    )
    .title("Table 14.1.2", "Subject Disposition", "All Randomised Subjects")
    .style(columns="row", indent_by="level")
    .style(columns=["placebo", "drug_50", "drug_100"], align="decimal")
)

report.save(
    "disposition.pdf",
    "disposition.docx",
    "disposition.rtf",
    "disposition.xlsx",
    "disposition.md",
)
