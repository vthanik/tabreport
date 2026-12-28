"""A listing with a set number of rows on each page

`rows_per_page=` starts a new page after so many records, so the pages of the Word file
break at the same place as those of the PDF. With `keep_together="subject"` and
`keep_rows="all"`, a page ends only after the last record of a subject: a subject that does
not fit moves to the next page as a whole.

The titles, the column headers and the footnotes are on every page. The records are made up
for this example.
"""

import pandas as pd

import tabular_report as tr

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
    tr.Report(
        data,
        columns={
            "subject": "Subject",
            "arm": "Arm",
            "term": "Preferred term",
            "day": "Study day",
            "severity": "Severity",
        },
    )
    .title("Listing 16.2.8", "Adverse Events by Subject", "Safety Population")
    .footnote("Study day 1 is the day of the first dose.")
    .groups("subject", "arm", display="column")
    .page(
        rows_per_page=22,
        keep_together="subject",
        keep_rows="all",
        continuation="(continued)",
        page_header={"left": "Study ABC-123", "right": "Page {page} of {npages}"},
        full_width=True,
    )
)

report.save(
    "listing-pages.pdf", "listing-pages.docx", "listing-pages.rtf", "listing-pages.md"
)
