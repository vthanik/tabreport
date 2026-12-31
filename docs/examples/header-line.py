"""One line under the column headers

Some companies print a table with a single line, under the column headers.

A house style is a function that takes a report and gives it back. Write it once, and
put it into every table with `.pipe()`. `{page}`, `{npages}`, `{program}` and
`{datetime}` are filled in when the file is made.
"""

import tabreport as tr

data = tr.data.demographics()


def one_line(report):
    """A house style: one line under the column headers and nothing in bold."""
    return (
        report.page(
            lines={"top": "none", "bottom": "none"},
            spacing={"footnote": (1, 0)},
            page_header={
                "left": ["Protocol: ABC-123", "Population: Safety"],
                "right": ["Page {page} of {npages}", "Data as of: 01JAN2026"],
            },
            page_footer={"left": "{program} {datetime}"},
        )
        .style(part="title", bold=False)
        .style(part="header", bold=False)
        .style(part="group", bold=False)
    )


report = (
    tr.Report(
        data,
        columns={
            "stat_label": "",
            "placebo": "Placebo",
            "drug_50": "Drug 50",
            "drug_100": "Drug 100",
            "Total": "Total",
        },
    )
    .pipe(one_line)
    .title("Table 14.1.12", "Summary of Demographic Characteristics")
    .footnote(
        "Note: Percentages are based on the number of subjects in each arm.",
        "Note: SD = standard deviation.",
    )
    .show_n(
        {"placebo": 86, "drug_50": 96, "drug_100": 72, "Total": 254}, text="(N={n})"
    )
    .spanners({"Active treatment": ["drug_50", "drug_100"]})
    .groups("variable")
)

report.save(
    "header-line.pdf",
    "header-line.docx",
    "header-line.rtf",
    "header-line.xlsx",
    "header-line.md",
)
