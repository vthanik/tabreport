# tabular-report

Give it a data frame or a `great_tables` table. It lays the table out on pages and saves
it as PDF, Word, RTF and Markdown.

```python
import tabular_report as tr

(
    tr.Report(tr.data.demographics(), columns=["stat_label", "placebo", "drug_50"])
    .title("Demographics")
    .groups("variable")
    .save("demo.pdf", "demo.docx", "demo.rtf")
)
```

It is not published yet.

- **Website:** run `python tools/build_site.py`, then open `site/_site/index.html`. This
  needs [Quarto](https://quarto.org). The build runs every example, and stops at the
  first error.
- **Tests:** `pytest -n 6`.
