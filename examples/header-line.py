"""One line under the column headings

Some companies print a table with a single line, under the column headings.

A house style is a function that takes a report and gives it back. Write it once, and
put it into every table with `.pipe()`. `{page}`, `{pages}`, `{program}` and
`{datetime}` are filled in when the file is made.
"""

import tabreport as tr

data = tr.data.demographics()


def one_line(report):
    """A house style: one line under the column headings and nothing in bold."""
    return (
        report.borders("above headings", "below table", visible=False)
        .title(bold=False)
        .column_headings(bold=False)
        .section_headings(bold=False)
        .page_header(
            left=["Protocol: ABC-123", "Population: Safety"],
            right=["Page {page} of {pages}", "Data as of: 01JAN2026"],
        )
        .page_footer(left="{program} {datetime}")
    )


report = (
    tr.Report(data, row_labels="stat_label", sections="variable")
    .pipe(one_line)
    .title("Table 14.1.12", "Summary of Demographic Characteristics")
    .column_headings(
        {
            "placebo": "Placebo",
            "Active treatment": {"drug_50": "Drug 50", "drug_100": "Drug 100"},
            "Total": "Total",
        },
        n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72, "Total": 254},
    )
    .add_footnote(
        "Note: Percentages are based on the number of subjects in each arm.",
        "Note: SD = standard deviation.",
    )
)

report.save(
    "header-line.pdf",
    "header-line.docx",
    "header-line.rtf",
    "header-line.xlsx",
    "header-line.md",
)
