"""ECG categories

QTc results are counted by the limits that regulators ask for. The numbers are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["block", "row", "placebo", "drug_50", "drug_100"],
    data=[
        ("Worst QTcF after baseline",      "≤ 450 ms",        "79 (91.9)", "85 (88.5)", "62 (86.1)"),
        ("Worst QTcF after baseline",      "> 450 to 480 ms", "6 (7.0)",   "9 (9.4)",   "8 (11.1)"),
        ("Worst QTcF after baseline",      "> 480 to 500 ms", "1 (1.2)",   "1 (1.0)",   "2 (2.8)"),
        ("Worst QTcF after baseline",      "> 500 ms",        "0",         "1 (1.0)",   "0"),
        ("Largest increase from baseline", "≤ 30 ms",         "80 (93.0)", "86 (89.6)", "63 (87.5)"),
        ("Largest increase from baseline", "> 30 to 60 ms",   "6 (7.0)",   "9 (9.4)",   "8 (11.1)"),
        ("Largest increase from baseline", "> 60 ms",         "0",         "1 (1.0)",   "1 (1.4)"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="row", sections="block")
    .title("Table 14.3.5.2", "QTcF Interval by Category", "Safety Population")
    .column_labels(
        {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"},
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72},
        row_labels="Parameter\n  Category",
    )
    .add_footnote("QTcF = QT interval corrected with the Fridericia formula.")
)

report.save("ecg.pdf", "ecg.docx", "ecg.rtf", "ecg.xlsx", "ecg.md")
