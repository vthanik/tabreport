{{signature}}

## See also

- [`Report.page_footer`](page_footer.md) does the same at the bottom.
- [Words in curly brackets](../guide/placeholders.md) lists all words that are filled in.

## Examples

### Print text at the top of each page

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

report.page_header(
    left=["Study ABC-123", "Final analysis"], right="Page {page} of {pages}"
)
```

A list prints one line for each of its texts.

### Count the pages of each table

In a file with several tables, `{page}` goes on from table to table. `{table_page}` begins at 1 in each table, and
`{table_pages}` is the number of its pages:

```{.python .pages}
tr.Report([report, report.title("Demographics, again")]).page_header(
    left="Page {page} of {pages}", right="{table_page} of {table_pages}"
)
```

### Print text in the middle

A later call changes only the sides that it names. Here `left=` and `right=` stay:

```{.python .pages}
report = report.page_header(left="Study ABC-123", right="Page {page} of {pages}")

report.page_header(center="Draft")
```

### Change the look

The look is for all three sides:

```{.python .pages}
report.page_header(fontsize=8, italic=True, color="dimgray")
```

```{.python .pages}
report.page_header(bold=True, underline=True, background="#e8eef6")
```

### Print no page header

`visible=False` is useful if [your theme](own_theme.md) has a page header and one table needs none:

```{.python .pages}
ours = tr.Theme().page_header(right="Page {page} of {pages}")

age = tr.Report(
    demo.head(5), row_labels="stat_label", columns=["placebo"]
).column_headers({"placebo": "Placebo"})
age.theme(ours).page_header(visible=False)
```

### When a word is not known

```{.python .error}
report.page_header(right="Page {page} of {npages}")
```
