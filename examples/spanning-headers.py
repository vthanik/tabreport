"""Headers over several columns

A dictionary inside `.column_headers()` is a header over several columns. One more inside
it adds a second level.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(data, row_labels="stat_label", row_groups="variable")
    .title("Table 14.1.9", "Demographics", "Safety Population")
    .column_headers({
            "Treatment": {
                "placebo": "Placebo",
                "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"},
            },
            "Total": "Total",
        })
    .row_labels(header="Parameter\n  Statistic")
)

report.save(
    "spanning-headers.pdf",
    "spanning-headers.docx",
    "spanning-headers.rtf",
    "spanning-headers.xlsx",
    "spanning-headers.md",
)
