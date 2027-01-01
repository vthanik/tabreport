"""Vital signs by visit

Vital signs repeat the same statistics for each parameter and visit. Two section
columns give two levels of headings.
"""

import tabreport as tr

data = tr.data.vital_signs()

report = (
    tr.Report(data, row_labels="stat_label", sections=["param", "visit"])
    .title("Table 14.3.5.1", "Vital Signs by Visit", "Safety Population")
    .row_labels("Vital Test\n  Visit\n    Statistic")
    .column_headings(
        {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"},
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72},
    )
    .page_breaks(keep_together="visit")
)

report.save(
    "vital-signs.pdf",
    "vital-signs.docx",
    "vital-signs.rtf",
    "vital-signs.xlsx",
    "vital-signs.md",
)
