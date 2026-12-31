"""Exposure-adjusted adverse events

When the arms are treated for different lengths of time, a rate for each 100
patient-years is easier to compare than a percentage. The numbers come from the public CDISC pilot study.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["term", "level", "placebo_n", "placebo_rate", "drug_50_n", "drug_50_rate", "drug_100_n", "drug_100_rate"],
    data=[
        ("Any adverse event",         0, "65", "186.8", "84", "372.0", "68", "307.4"),
        ("General disorders",         0, "21", "60.3",  "51", "225.9", "36", "162.7"),
        ("Application site pruritus", 1, "6",  "17.2",  "23", "101.9", "21", "94.9"),
        ("Application site erythema", 1, "3",  "8.6",   "13", "57.6",  "14", "63.3"),
        ("Skin disorders",            0, "20", "57.5",  "39", "172.7", "39", "176.3"),
        ("Pruritus",                  1, "8",  "23.0",  "21", "93.0",  "25", "113.0"),
        ("Rash",                      1, "5",  "14.4",  "13", "57.6",  "8",  "36.2"),
    ],
)  # fmt: skip

report = (
    tr.Report(
        data,
        columns={
            "term": "System organ class\n  Preferred term",
            "placebo_n": "n",
            "placebo_rate": "Rate",
            "drug_50_n": "n",
            "drug_50_rate": "Rate",
            "drug_100_n": "n",
            "drug_100_rate": "Rate",
        },
    )
    .title(
        "Table 14.3.1.5",
        "Exposure-Adjusted Rates of Adverse Events",
        "Safety Population",
    )
    .footnote(
        "PY = patient-years of exposure.",
        "Rate = 100 x subjects with the event / patient-years.",
    )
    .style(columns="term", indent_by="level")
    .style(
        columns=[
            "placebo_n",
            "placebo_rate",
            "drug_50_n",
            "drug_50_rate",
            "drug_100_n",
            "drug_100_rate",
        ],
        align="decimal",
    )
    .spanners(
        {
            "Placebo\nN=86, PY=34.8": ["placebo_n", "placebo_rate"],
            "Drug 50\nN=96, PY=22.6": ["drug_50_n", "drug_50_rate"],
            "Drug 100\nN=72, PY=22.1": ["drug_100_n", "drug_100_rate"],
        }
    )
)

report.save(
    "ae-exposure-adjusted.pdf",
    "ae-exposure-adjusted.docx",
    "ae-exposure-adjusted.rtf",
    "ae-exposure-adjusted.xlsx",
    "ae-exposure-adjusted.md",
)
