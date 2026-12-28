"""Headings over several columns

`.spanners()` puts a heading above several columns. A dictionary inside the list adds a
second level.
"""

import tabular_report as tr

data = tr.data.demographics()

report = (
    tr.Report(
        data,
        columns={
            "stat_label": "Parameter\n  Statistic",
            "placebo": "Placebo",
            "drug_50": "50 mg",
            "drug_100": "100 mg",
            "Total": "Total",
        },
    )
    .title("Table 14.1.1", "Demographics", "Safety Population")
    .style(columns=["placebo", "drug_50", "drug_100", "Total"], align="decimal")
    .spanners({"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]})
    .groups("variable")
)

report.save(
    "spanning-headers.pdf",
    "spanning-headers.docx",
    "spanning-headers.rtf",
    "spanning-headers.md",
)
