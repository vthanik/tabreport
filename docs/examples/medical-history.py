"""Medical history

Medical history has the same layout as adverse events: body systems, with the terms
indented below. The numbers come from the public CDISC pilot study. The table shows
the most frequent terms.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["term", "level", "placebo", "drug_50", "drug_100", "Total"],
    data=[
        ("Surgical and medical procedures",                 0, "45 (52.3)", "68 (70.8)", "46 (63.9)", "159 (62.6)"),
        ("Hysterectomy",                                    1, "9 (10.5)",  "16 (16.7)", "9 (12.5)",  "34 (13.4)"),
        ("Appendicectomy",                                  1, "8 (9.3)",   "5 (5.2)",   "10 (13.9)", "23 (9.1)"),
        ("Tonsillectomy",                                   1, "7 (8.1)",   "10 (10.4)", "4 (5.6)",   "21 (8.3)"),
        ("Musculoskeletal and connective tissue disorders", 0, "37 (43.0)", "46 (47.9)", "35 (48.6)", "118 (46.5)"),
        ("Arthritis",                                       1, "14 (16.3)", "20 (20.8)", "13 (18.1)", "47 (18.5)"),
        ("Osteoarthritis",                                  1, "7 (8.1)",   "8 (8.3)",   "5 (6.9)",   "20 (7.9)"),
        ("Gastrointestinal disorders",                      0, "29 (33.7)", "35 (36.5)", "22 (30.6)", "86 (33.9)"),
        ("Constipation",                                    1, "6 (7.0)",   "7 (7.3)",   "7 (9.7)",   "20 (7.9)"),
        ("Dyspepsia",                                       1, "10 (11.6)", "2 (2.1)",   "5 (6.9)",   "17 (6.7)"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "term": "System organ class\n  Preferred term",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title("Table 14.1.6", "Medical History", "Safety Population")
    .style(columns="term", indent_by="level")
    .show_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
    .style(rows={"level": 0}, bold=True)
)

report.save(
    "medical-history.pdf",
    "medical-history.docx",
    "medical-history.rtf",
    "medical-history.xlsx",
    "medical-history.md",
)
