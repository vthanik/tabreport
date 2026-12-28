"""Adverse events by system organ class and preferred term

Each system organ class (SOC) is followed by its preferred terms, most frequent first.
Sort the data before you give it to `Report()`, on the counts and not on the printed
text: as text, `9 (10.5)` comes after `10 (11.6)`.

The table is longer than one page. `keep_together="soc"` with `keep_rows="all"` ends a page
only between two classes, and `continuation=` marks the pages after the first. A class that
is longer than a page is still split, but its heading never stands alone at the bottom.
"""

import tabular_report as tr

data = tr.data.adverse_events()

report = (
    tr.Report(
        data,
        columns={
            "term": "System Organ Class\n  Preferred Term",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .title(
        "Table 14.3.2",
        "Adverse Events by System Organ Class and Preferred Term",
        "Safety Population",
    )
    .footnote("A subject is counted once in each row.")
    .big_n({"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254})
    .style(columns="term", indent_by="indent_level")
    .style(rows={"row_type": "soc"}, bold=True)
    .page(keep_together="soc", keep_rows="all", continuation="(continued)")
)

report.save("ae-soc-pt.pdf", "ae-soc-pt.docx", "ae-soc-pt.rtf", "ae-soc-pt.md")
