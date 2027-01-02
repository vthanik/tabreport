"""Fonts, colours and borders

The theme sets the font of the whole table. `.cells()` and `.borders()` change the cells and
the lines you choose.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["stat_label", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Any TEAE",                     "65 (75.6)", "84 (87.5)", "68 (94.4)", "217 (85.4)"),
        ("Any Serious AE (SAE)",         "0 (0.0)",   "2 (2.1)",   "1 (1.4)",   "3 (1.2)"),
        ("Any AE Related to Study Drug", "43 (50.0)", "77 (80.2)", "64 (88.9)", "184 (72.4)"),
        ("Any AE Leading to Death",      "2 (2.3)",   "1 (1.0)",   "0 (0.0)",   "3 (1.2)"),
        ("Any AE Recovered / Resolved",  "47 (54.7)", "61 (63.5)", "49 (68.1)", "157 (61.8)"),
        ("  Maximum severity: Mild",     "36 (41.9)", "21 (21.9)", "20 (27.8)", "77 (30.3)"),
        ("  Maximum severity: Moderate", "24 (27.9)", "47 (49.0)", "40 (55.6)", "111 (43.7)"),
        ("  Maximum severity: Severe",   "5 (5.8)",   "16 (16.7)", "8 (11.1)",  "29 (11.4)"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, row_labels="stat_label")
    .title("Table 14.3.1.7", "Overview of Adverse Events", "Safety Population")
    .theme(tr.Theme().font("Arial", fontsize=10))
    .column_labels(
        {
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
        color="white",
        background="navy",
        row_labels="Subjects with",
    )
    .cells(
        columns=["placebo", "drug_50", "drug_100", "Total"], align="decimal", width=0.9
    )
    .cells(rows="Any TEAE", bold=True)
    .cells(
        rows="Any Serious AE (SAE)",
        columns="drug_50",
        color="firebrick",
        underline=True,
    )
    .cells(columns="Total", background="#f2f2f2")
    .borders("all")
    .borders("left", columns="Total", linestyle="double", linewidth=1, color="navy")
)

report.save(
    "fonts-borders.pdf",
    "fonts-borders.docx",
    "fonts-borders.rtf",
    "fonts-borders.xlsx",
    "fonts-borders.md",
)
