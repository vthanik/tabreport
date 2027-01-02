---
title: Tables and figures on paper, from Python
---

<div class="hero" markdown>
<div markdown>

# Tables and figures on paper, from Python

Give it a data frame, a `great_tables` table or a plot. You get PDF, Word, RTF and Excel files with
titles, column headers and footnotes, on every page if the table is long.

<div class="go" markdown>
[Get started](guide/start.md){ .md-button .md-button--primary }
[See the examples](examples/index.md){ .md-button }
</div>

</div>
<div markdown>

```{.python .quiet}
import tabreport as tr

demo = tr.data.demographics()
arms = {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
subjects = {"Placebo": 86, "Drug 50": 96, "Drug 100": 72}
(
    tr.Report(demo, row_labels="stat_label", row_groups="variable", columns=list(arms))
    .title("Table 14.1.1", "Demographics", "Safety Population")
    .column_headers(arms, n=subjects)
    .add_footnote({"SD": "standard deviation"})
)
```

</div>
</div>

## Build a table one step at a time

A report is one chain. Each step adds one thing. The new lines are marked.

=== "1. Data"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="3 5"}
    import tabreport as tr

    demo = tr.data.demographics()

    tr.Report(demo)
    ```

    One row of the data frame is one row of the table. Nothing is calculated for you.

    </div>
    <div markdown>

    ```{.python .quiet}
    tr.Report(demo.head(8))
    ```

    </div>
    </div>

=== "2. Columns"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="4 5 7"}
    (
        tr.Report(
            demo,
            row_labels="stat_label",
            columns=["placebo", "drug_50", "drug_100"],
        ).column_headers(
            {"placebo": "Placebo", "drug_50": "Drug 50", "drug_100": "Drug 100"}
        )
    )
    ```

    Say which column names the rows. Then pick the other columns in their order, and write the text above them.

    </div>
    <div markdown>

    ```{.python .quiet}
    tr.Report(demo.head(8), row_labels="stat_label", columns=list(arms)).column_headers(
        arms
    )
    ```

    </div>
    </div>

=== "3. Row groups"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="5 9"}
    (
        tr.Report(
            demo,
            row_labels="stat_label",
            row_groups="variable",
            columns=[...],
        ).column_headers(
            {...},
            n={"Placebo": 86, "Drug 50": 96, "Drug 100": 72},
        )
    )
    ```

    Each row group gets its name on a line above it. The number of subjects stands below the name of its column, and
    the decimal points are lined up.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = tr.Report(
        demo, row_labels="stat_label", row_groups="variable", columns=list(arms)
    )
    step = step.column_headers(arms, n=subjects)
    step
    ```

    </div>
    </div>

=== "4. Words"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="4 5 6"}
    (
        tr.Report(demo, row_labels=..., row_groups=..., columns=[...])
        .column_headers({...}, n={...})
        .title("Table 14.1.1", "Demographics")
        .add_footnote("Source: the public CDISC pilot study.")
        .add_footnote("Standard deviation.", rows="Mean (SD)")
    )
    ```

    A footnote with a place gets a mark. The same mark is printed at that place.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = (
        step.title("Table 14.1.1", "Demographics")
        .add_footnote("Source: the public CDISC pilot study.")
        .add_footnote("Standard deviation.", rows="Mean (SD)")
    )
    step
    ```

    </div>
    </div>

=== "5. Look"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="6 7 8"}
    (
        tr.Report(demo, row_labels=..., row_groups=..., columns=[...])
        .column_headers({...}, n={...})
        .title("Table 14.1.1", "Demographics")
        .add_footnote(...)
        .theme(tr.Theme().font("Arial", fontsize=9))
        .row_groups(color="seagreen")
        .cells(columns="Drug 100", background="honeydew")
    )
    ```

    Each part has a step of its own. A theme holds the look for all your tables.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = (
        step.theme(tr.Theme().font("Arial", fontsize=9))
        .row_groups(color="seagreen")
        .cells(columns="Drug 100", background="honeydew")
    )
    step
    ```

    </div>
    </div>

=== "6. Files"

    ```{.python .skip hl_lines="4"}
    (
        tr.Report(demo, row_labels=..., row_groups=..., columns=[...])
        ...
        .save("demo.pdf", "demo.docx", "demo.rtf", "demo.xlsx")
    )
    ```

    One step writes all the files, with the same columns and the same text in each. You
    need no Word, no LaTeX and no browser for it.

    [All kinds of files](guide/files.md)

## Know the parts

Every part of the page has a name, and one step makes it.

{{guide/parts.svg}}

[What each part is](guide/parts.md)

## Keep the tables you already have

A finished `great_tables` table keeps its fonts, colours, lines and groups. You add the
page layout: paper size, margins, and lines at the top and bottom of each page.

```python
from great_tables import GT, loc, style
from great_tables.data import countrypops

most = countrypops.query("year == 2024").nlargest(5, "population")

table = (
    GT(most[["country_name", "country_code_3", "population"]])
    .tab_header("The five largest countries", "Population in 2024")
    .cols_label(country_name="Country", country_code_3="Code", population="People")
    .fmt_integer("population")
    .tab_style(style.fill("honeydew"), loc.body("population", rows=[0, 1]))
)

tr.Report(table)
```

[Tables from `great_tables`](guide/great-tables.md)

## Install it

You type `tabreport` to install and to import it, and you say "tabular report".

```bash
pip install git+https://github.com/vthanik/tabreport pandas
```

You need Python 3.11 or newer. The package is a first version and not on PyPI yet, so names can still
change. [Installation](guide/install.md) explains each step, how to update, and what to add for tables of
`great_tables`.
