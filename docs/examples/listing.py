"""Listing

A listing prints one line for each record. The subject is printed once and left blank
until it changes. The records are made up for this example.
"""

import pandas as pd

import tabreport as tr

data = pd.DataFrame(
    columns=["subject", "arm", "term", "start", "end", "severity", "related"],
    data=[
        ("001-101", "Placebo",  "Headache",                  "03JAN2026", "04JAN2026", "Mild",     "No"),
        ("001-101", "Placebo",  "Nausea",                    "10JAN2026", "12JAN2026", "Mild",     "Yes"),
        ("001-104", "Drug 100", "Application site erythema", "05JAN2026", None,        "Moderate", "Yes"),
        ("001-104", "Drug 100", "Pruritus",                  "07JAN2026", "19JAN2026", "Moderate", "Yes"),
        ("001-104", "Drug 100", "Dizziness",                 "21JAN2026", "22JAN2026", "Mild",     "No"),
        ("002-203", "Drug 50",  "Diarrhoea",                 "11JAN2026", "13JAN2026", "Mild",     "No"),
    ],
)  # fmt: skip

report = (
    tr.Report(data, sections=["subject", "arm"])
    .title("Listing 16.2.7.1", "Adverse Events", "Safety Population")
    .section_labels(own_column=True)
    .column_labels(
        {
            "subject": "Subject",
            "arm": "Arm",
            "term": "Preferred term",
            "start": "Start",
            "end": "End",
            "severity": "Severity",
            "related": "Related",
        }
    )
    .cells(columns="end", when="missing", text="Ongoing")
    .add_footnote("Sorted by subject and start date.")
    .page(width="100%")
)

report.save("listing.pdf", "listing.docx", "listing.rtf", "listing.xlsx", "listing.md")
