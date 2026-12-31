"""Adverse events with event counts

Each arm has two columns: the subjects with the event, and the number of events.
The numbers come from the public CDISC pilot study. The table shows part of the terms.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["term", "level", "placebo_n", "placebo_e", "drug_50_n", "drug_50_e", "drug_100_n", "drug_100_e"],
    data=[
        ("Any adverse event",           0, "65 (75.6)", "281", "84 (87.5)", "427", "68 (94.4)", "414"),
        ("General disorders",           0, "21 (24.4)", "46",  "51 (53.1)", "124", "36 (50.0)", "118"),
        ("Application site pruritus",   1, "6 (7.0)",   "10",  "23 (24.0)", "33",  "21 (29.2)", "34"),
        ("Application site erythema",   1, "3 (3.5)",   "3",   "13 (13.5)", "21",  "14 (19.4)", "22"),
        ("Application site dermatitis", 1, "5 (5.8)",   "9",   "9 (9.4)",   "15",  "7 (9.7)",   "12"),
        ("Skin disorders",              0, "20 (23.3)", "45",  "39 (40.6)", "111", "39 (54.2)", "100"),
        ("Pruritus",                    1, "8 (9.3)",   "11",  "21 (21.9)", "31",  "25 (34.7)", "36"),
        ("Erythema",                    1, "8 (9.3)",   "12",  "14 (14.6)", "22",  "14 (19.4)", "22"),
        ("Rash",                        1, "5 (5.8)",   "9",   "13 (13.5)", "18",  "8 (11.1)",  "13"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "term": "System organ class\n  Preferred term",
            "placebo_n": "n (%)",
            "placebo_e": "E",
            "drug_50_n": "n (%)",
            "drug_50_e": "E",
            "drug_100_n": "n (%)",
            "drug_100_e": "E",
        },
    )
    .title(
        "Table 14.3.1.4",
        "Subjects with Adverse Events and Number of Events",
        "Safety Population",
    )
    .footnote("n = subjects with at least one event. E = number of events.")
    .style(columns="term", indent_by="level")
    .style(
        columns=[
            "placebo_n",
            "placebo_e",
            "drug_50_n",
            "drug_50_e",
            "drug_100_n",
            "drug_100_e",
        ],
        align="decimal",
    )
    .spanners(
        {
            "Placebo\nN=86": ["placebo_n", "placebo_e"],
            "Drug 50\nN=96": ["drug_50_n", "drug_50_e"],
            "Drug 100\nN=72": ["drug_100_n", "drug_100_e"],
        }
    )
)

report.save(
    "ae-events.pdf", "ae-events.docx", "ae-events.rtf", "ae-events.xlsx", "ae-events.md"
)
