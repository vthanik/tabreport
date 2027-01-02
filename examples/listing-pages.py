"""A listing that keeps each subject together

With `keep_together=True`, a page ends only after the last record of a subject: a subject
that does not fit moves to the next page as a whole.

The titles, the column labels and the footnotes are on every page. The records are made up
for this example.
"""

import pandas as pd

import tabreport as tr

terms = ["Headache", "Nausea", "Application site erythema", "Pruritus", "Dizziness"]
arms = ["Placebo", "Drug 50", "Drug 100"]
sizes = [4, 6, 3, 7, 5, 2, 6, 4, 8]  # events of each subject

data = pd.DataFrame(
    [
        {
            "subject": f"00{1 + i // 4}-{101 + i}",
            "arm": arms[i % 3],
            "term": terms[(2 * i + j) % 5],
            "day": 3 + 9 * j + i,
            "severity": ["Mild", "Moderate"][(i + j) % 4 == 3],
        }
        for i, size in enumerate(sizes)
        for j in range(size)
    ]
)

report = (
    tr.Report(data, sections=["subject", "arm"])
    .title("Listing 16.2.7.2", "Adverse Events by Subject", "Safety Population")
    .section_labels(own_column=True)
    .column_labels(
        {
            "subject": "Subject",
            "arm": "Arm",
            "term": "Preferred term",
            "day": "Study day",
            "severity": "Severity",
        }
    )
    .page_header(left="Study ABC-123", right="Page {page} of {pages}")
    .page_breaks(keep_together=True)
    .page(width="100%")
)

report.save(
    "listing-pages.pdf",
    "listing-pages.docx",
    "listing-pages.rtf",
    "listing-pages.xlsx",
    "listing-pages.md",
)
