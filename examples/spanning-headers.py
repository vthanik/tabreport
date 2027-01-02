"""Labels over several columns

A dictionary inside `.column_labels()` is a label over several columns. One more inside
it adds a second level.
"""

import tabreport as tr

data = tr.data.demographics()

report = (
    tr.Report(data, row_labels="stat_label", sections="variable")
    .title("Table 14.1.9", "Demographics", "Safety Population")
    .column_labels(
        {
            "Treatment": {
                "placebo": "Placebo",
                "Active drug": {"drug_50": "50 mg", "drug_100": "100 mg"},
            },
            "Total": "Total",
        },
        row_labels="Parameter\n  Statistic",
    )
)

report.save(
    "spanning-headers.pdf",
    "spanning-headers.docx",
    "spanning-headers.rtf",
    "spanning-headers.xlsx",
    "spanning-headers.md",
)
