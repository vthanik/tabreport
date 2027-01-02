"""Vital signs by visit

Vital signs repeat the same statistics for each parameter and visit. Two variables
in `row_groups=` give two levels of names.
"""

import tabreport as tr

data = tr.data.vital_signs()

report = (
    tr.Report(data, row_labels="stat_label", row_groups=["param", "visit"], columns=["placebo", "drug_50", "drug_100"])
    .title("Table 14.3.5.1", "Vital Signs by Visit", "Safety Population")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}, n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72})
    .row_labels(header="Vital Test\n  Visit\n    Statistic")
    .page_breaks(keep_together="visit")
)

report.save(
    "vital-signs.pdf",
    "vital-signs.docx",
    "vital-signs.rtf",
    "vital-signs.xlsx",
    "vital-signs.md",
)
