"""Adverse events by system organ class and preferred term

Each system organ class (SOC) is followed by its preferred terms, most frequent first.
Sort the data before you give it to `Report()`, on the counts and not on the printed
text: as text, `9 (10.5)` comes after `10 (11.6)`.

The table is longer than one page. `keep_together=True` ends a page only between two
classes. Only a class that is longer than a page is split, and its label then stands on
the next page again, with "(continued)".

The data hold only the ten most frequent classes with their five most frequent terms, and
the counts of a class and the total cover only these terms.
"""

import tabreport as tr

data = tr.data.adverse_events()

report = (
    tr.Report(data, row_labels="term", indent="indent_level", columns=["placebo", "drug_50", "drug_100", "Total"])
    .title(
        "Table 14.3.1.2",
        "Adverse Events by System Organ Class and Preferred Term",
        "Safety Population",
    )
    .column_headers({
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        }, n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72, "Total": 254})
    .row_labels(header="System Organ Class\n  Preferred Term")
    .add_footnote(
        "A subject is counted once in each row.",
        "Only the ten most frequent classes and their five most frequent terms count.",
    )
    .cells(rows={"row_type": "soc"}, bold=True)
    .page_breaks(keep_together=True)
)

report.save(
    "ae-soc-pt.pdf", "ae-soc-pt.docx", "ae-soc-pt.rtf", "ae-soc-pt.xlsx", "ae-soc-pt.md"
)
