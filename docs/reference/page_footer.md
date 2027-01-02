{{signature}}

## See also

- [`Report.page_header`](page_header.md) does the same at the top.
- [Words in curly brackets](../guide/placeholders.md) lists all words that are filled in.

## Examples

### Print text at the bottom of each page

```{.python .pages}
import tabreport as tr

demo = tr.data.demographics()
report = (
    tr.Report(
        demo,
        row_labels="stat_label",
        row_groups="variable",
        columns=["placebo", "drug_50"],
    )
    .title("Demographics")
    .column_headers({"placebo": "Placebo", "drug_50": "Drug 50"})
)

report.page_footer(left="{program}", right="{datetime}", fontsize=8)
```

`{program}` is the name of your Python file, and `{datetime}` the time at which the table is made.

### Print several lines, and text in the middle

A list prints one line for each of its texts:

```{.python .pages}
report.page_footer(
    left=["Program: {program}", "Made on {datetime} UTC"],
    center="Confidential",
    right="Page {page} of {pages}",
)
```

### Change the look

The look is for all three sides:

```{.python .pages}
report = report.page_footer(left="Study ABC-123", right="Page {page} of {pages}")

report.page_footer(italic=True, color="dimgray")
```

```{.python .pages}
report.page_footer(bold=True, underline=True, background="#e8eef6")
```

### Print no page footer

`visible=False` is useful if [your theme](own_theme.md) has a page footer and one table needs none:

```{.python .pages}
ours = tr.Theme().page_footer(left="Made on {datetime} UTC")

age = tr.Report(
    demo.head(5), row_labels="stat_label", columns=["placebo"]
).column_headers({"placebo": "Placebo"})
age.theme(ours).page_footer(visible=False)
```

### When a word is not known

```{.python .error}
report.page_footer(left="{programme}")
```
